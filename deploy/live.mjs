import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'
import { GameWindow } from './window-session.mjs'
import { join } from 'node:path'
import { parseArgs } from 'node:util'
import { existsSync, writeSync, readFileSync, writeFileSync } from 'node:fs'
import { createHash, randomUUID } from 'node:crypto'
import { setTimeout as sleep } from 'node:timers/promises'
import { controller } from './keyboard.mjs'
import { focusGame } from './native.mjs'
import { race } from './controller.mjs'
import { binary, defaultStrategy, engine } from './engine.mjs'
import { reserve } from './safety.mjs'
import { runSeries, policy, givesUp } from './series.mjs'
import { faultKind } from './recovery.mjs'
import { reconcile } from './result.mjs'
import { openLog, closeLog, configuration, dataDir, logDir, replayUrl } from './runtime.mjs'

export async function runBatch(
  args,
  {
    window,
    abort,
    emit = () => {},
    loadBrowser = () => import('./browser.mjs'),
    makeEngine = engine,
    makeController = controller,
    launcherPid,
    activate = focusGame,
    runRace = race,
    dir = logDir,
    safetyDir,
  },
) {
  let code = 0
  const { values: v } = parseArgs({
    args,
    options: {
      'one-confirmed-game': { type: 'boolean' },
      engineering: { type: 'boolean' },
      attempts: { type: 'string' },
      minutes: { type: 'string' },
      target: { type: 'string' },
      rate: { type: 'string' },
      'finish-rate': { type: 'string' },
      'reload-once': { type: 'boolean' },
      'give-up': { type: 'boolean' },
      strategy: { type: 'string' },
      pps: { type: 'string', default: '2' },
      bound: { type: 'string' },
    },
  })
  const engineering = v.engineering === true
  assert(
    [engineering, v['one-confirmed-game'], v.attempts !== undefined].filter(Boolean).length <= 1,
    'choose exactly one launch mode',
  )
  if (!v['one-confirmed-game'] && !engineering && v.attempts === undefined) {
    console.log('Disarmed. Read deploy/README.md before authorizing one game.')
    return 0
  }
  let account, url
  const strategy = v.strategy ?? (engineering ? 'flux' : defaultStrategy),
    pps = Number(v.pps),
    bound = v.bound === undefined ? null : Number(v.bound)
  configuration({ strategy, pps, bound })
  if (engineering)
    assert(strategy === 'flux' && pps === 2 && bound === null, 'wrong engineering configuration')
  const opts = policy({
    attempts: ['goal', 'time'].includes(v.attempts) ? v.attempts : Number(v.attempts ?? 1),
    bound,
    minutes: v.minutes === undefined ? null : Number(v.minutes),
    target: v.target === undefined ? null : Number(v.target),
    rate: Number(v.rate ?? 6),
    finishRate: Number(v['finish-rate'] ?? 6),
    reloadOnce: v['reload-once'] ?? false,
    giveUp: v['give-up'] ?? false,
  })
  assert(!opts.giveUp || givesUp(strategy, bound), '提早重開只支援 V2 Wide 48 Net、Trial 與 Luck。')
  const { attempts } = opts
  assert(!v.attempts || attempts !== 1, 'use --one-confirmed-game for single entry')
  assert(existsSync(binary('sample')), '請先執行 deploy/build.ps1（Linux 為 build.sh）建置畫面取樣器。')
  const batch = randomUUID()
  let id, fd, started, index
  const signal = abort.signal
  let possibleFinish = false
  function log(event, data) {
    if (event === 'terminal_attempt') possibleFinish = true
    if (event === 'restart') window.previous = { status: 'operation' }
    if ((event === 'incident' || event === 'resample') && io) data = { ...data, sample: io.diagnostic() }
    const ms = Number((performance.now() - started).toFixed(3))
    writeSync(fd, JSON.stringify({ event, ms, ...data }) + '\n')
    if (
      [
        'session',
        'profile',
        'settling',
        'reuse',
        'reload',
        'start',
        'opening',
        'decision',
        'lock',
        'terminal_attempt',
        'game',
        'replay',
        'stop',
        'recovery',
        'resample',
      ].includes(event)
    ) {
      // Only progress and results go to the launcher. No page handles, samples or decision inputs.
      const { locked, remaining, keys, pps, status, reason, decision_ms, replay } = data
      emit({
        event,
        id,
        ms,
        locked,
        remaining,
        keys,
        pps,
        status,
        reason,
        decision_ms,
        ...(event === 'game' && data.combo ? { combo: true } : {}),
        ...(event === 'game' && data.leave !== undefined ? { left: true } : {}),
        replay,
        index,
        attempts,
      })
    }
    if (event === 'lock')
      console.log(
        strategy,
        '|',
        data.locked,
        'pcs |',
        100 - data.remaining,
        '/ 100 |',
        data.keys,
        'keys |',
        data.pps.toFixed(2),
        'PPS',
      )
    if (['caption', 'result', 'stop', 'replay', 'game', 'capture', 'opening'].includes(event))
      console.log(event, data)
  }
  let release, context, bot, io
  let finished = false
  let waitStart
  function update(event, data) {
    emit({ event, id, ...data })
  }
  async function visibleLinks(page) {
    return (
      await page.evaluate(() =>
        [...document.querySelectorAll('a[href*="/replay/"]')]
          .filter((a) => a.checkVisibility())
          .map((a) => a.href),
      )
    ).filter(replayUrl)
  }
  async function collectResult(page) {
    // No game inputs after a potential last drop, even when its overlay was
    // unrecognised. Read only the visible stage and the site's replay links.
    for (let i = 0; i < 35; i++) {
      await sleep(400, undefined, { signal })
      signal.throwIfAborted()
      if (page.url() !== url) return
      const { links, stage } = await page.evaluate(() => ({
        links: [...document.querySelectorAll('a[href*="/replay/"]')]
          .filter((a) => a.checkVisibility())
          .map((a) => a.href),
        stage: document.getElementById('stage')?.innerText.slice(0, 400) ?? '',
      }))
      const replay = window.replays.take(links)
      if (i === 0 || replay || i === 34)
        log('result_view', { stage: stage.replaceAll(account, '[profile]') })
      if (replay) {
        log('replay', { replay })
        return replay
      }
    }
  }
  function interrupt(reason) {
    if (!signal.aborted) abort.abort(Error(reason))
  }
  const killEngine = () => bot?.stop()
  signal.addEventListener('abort', killEngine, { once: true })
  console.log(
    'Private Cheese 100L |',
    strategy,
    '| PPS cap',
    pps,
    '| Bound',
    bound ?? 'off',
    '| Esc or Ctrl+C stops |',
    batch,
  )
  let page,
    previous = window.previous
  const bind = () =>
    makeController(page, { url, account, log, signal, das: 133, native: true, onInterrupt: interrupt })
  async function play(number, entered, method, inTime) {
    const waitMs = waitStart === undefined ? 0 : Math.max(0, performance.now() - waitStart)
    waitStart = undefined
    index = number
    id = randomUUID()
    fd = openLog(dir, id)
    started = performance.now()
    finished = possibleFinish = false
    release = undefined
    try {
      signal.throwIfAborted()
      bot = makeEngine(strategy, bound, opts.giveUp ? { pps, every: 60 / opts.rate } : null)
      const sha256 = createHash('sha256')
        .update(readFileSync(binary('decide')))
        .digest('hex')
      log('session', {
        id,
        batch,
        index,
        attempts,
        options: opts,
        method,
        at: new Date().toISOString(),
        offline: false,
        engineering,
        strategy,
        pps,
        bound,
        decide_sha256: sha256,
      })
      const browser = await loadBrowser()
      account = browser.account
      url = browser.url
      abort.signal.throwIfAborted()
      if (index === 1) {
        const opened = await window.acquire(browser, signal, (data) => log('profile', data))
        context = opened.context
        page = opened.page
        if (opened.reused) {
          assert(method === 'F4', 'invalid reuse method')
          signal.throwIfAborted()
          io = await bind()
          if (launcherPid !== undefined) {
            await activate(page, launcherPid, signal, () => update('focus_wait', {}))
          }
          await io.guard()
          log('reuse', { method })
          window.replays.remember(await visibleLinks(page))
        } else assert(method === 'navigate', 'game window changed before restart')
      } else {
        await io.next(log)
      }
      abort.signal.throwIfAborted()
      assert(
        await page.evaluate(() => document.hasFocus() && !document.hidden),
        'profile tab not focused',
      )
      function debit() {
        abort.signal.throwIfAborted()
        assert(inTime(), '挑戰時間已到，未再開局。')
        assert(!release, 'duplicate game reservation')
        release = reserve(safetyDir ?? join(dataDir(), 'safety'), Date.now(), {
          engineering,
          strategy,
          pps,
          bound,
        })
        log('start', {
          mode: 'private-cheese-100',
          method: method === 'navigate' ? 'single navigation' : method,
        })
        entered()
      }
      if (method === 'navigate' || method === 'reload') {
        const ticket = method === 'reload' ? await io.reloadReady() : null
        debit()
        if (ticket) {
          assert.deepEqual(await io.guard(':reload'), ticket, 'changed before reload')
          abort.signal.throwIfAborted()
          log('reload', { reason: 'F4 synchronization timeout', method: 'same tab' })
        }
        if (ticket) {
          await io.close()
          io = undefined
        }
        signal.throwIfAborted()
        window.previous = { status: 'operation' }
        // Watch Esc and focus as soon as the game document is available,
        // including the wait for the private room and opening counter.
        await browser.standby(page, method === 'reload', signal, async () => {
          io = await bind()
        })
        signal.throwIfAborted()
        assert(io, 'missing game guard')
      }
      const first = await io.start(method === 'F4', previous, debit)
      window.previous = { status: 'operation' }
      signal.throwIfAborted()
      window.replays.remember(await visibleLinks(page))
      log('opening', { remaining: first.remaining, garbage_rows: first.garbage_rows })
      signal.throwIfAborted()
      let result = await runRace(io, bot, first, { pps, bound, giveUp: opts.giveUp })
      finished = ['finish', 'awaiting_replay'].includes(result.status)
      if (finished) {
        // Cancel collection without erasing an already verified finish.
        // A hidden counter without a fresh replay remains pending.
        try {
          const replay = await collectResult(page)
          result = reconcile(result, replay)
        } catch (error) {
          if (!signal.aborted) throw error
        }
      }
      if (result.status === 'finish' && result.elapsed_ms > 0)
        result.pps = (result.locked * 1000) / result.elapsed_ms
      log('game', result)
      window.previous = previous = result
      return result
    } catch (e) {
      if (io) log('last_visible_centres', { sample: io.diagnostic() })
      const reason = abort.signal.aborted
        ? signal.reason?.message === 'manual key or repeat: Escape' ||
          signal.reason?.name === 'AbortError'
          ? 'emergency stop'
          : String(signal.reason?.message ?? 'emergency stop')
        : !account
          ? 'Dedicated account missing or invalid'
          : String(e.message).split('\n')[0].replaceAll(account, '[profile]').slice(0, 180)
      const missedRestart = method === 'F4' && e.message === 'F4 synchronization timeout'
      const kind = missedRestart ? 'operation' : faultKind(e)
      if (release && !abort.signal.aborted && io && !possibleFinish && !finished && kind !== 'fatal') {
        try {
          await io.guard()
          const result = { status: kind, reason, ...(missedRestart ? { recovery: 'reload' } : {}) }
          log('game', result)
          window.previous = previous = result
          return result
        } catch {
          /* Never restart if we cannot prove the correct tab still owns focus. */
        }
      }
      log('stop', { reason })
      if (possibleFinish && !finished && !abort.signal.aborted && context?.pages().length === 1)
        await collectResult(context.pages()[0]).catch(() => {})
      code = 1
      return { status: 'error' }
    } finally {
      try {
        bot?.stop()
        log('settled', { waitMs })
      } finally {
        closeLog(fd, release, Date.now(), finished || possibleFinish)
      }
      update('saved', {})
    }
  }
  try {
    await runSeries({
      ...opts,
      resume: window.reusable,
      signal,
      play,
      guard: () => io.guard(),
      notify: (data) => {
        if (data.status === 'waiting') waitStart = performance.now()
        update('series', data)
      },
    })
  } catch (e) {
    if (code === 0)
      update('stop', {
        reason: signal.aborted ? 'emergency stop' : '工作階段已停止，請確認焦點、專用視窗和本機紀錄。',
      })
    code = 1
  } finally {
    signal.removeEventListener('abort', killEngine)
    try {
      await io?.close()
    } catch {
      window.unsafe = true
      update('stop', { reason: '未能確認按鍵已釋放，請關閉專用視窗後再啟動。' })
      code = 1
    }
    if (waitStart !== undefined && id) {
      writeFileSync(
        join(dir, id + '.jsonl.wait.json'),
        JSON.stringify({ id, batch, waitMs: Math.max(0, performance.now() - waitStart) }) + '\n',
        { flag: 'wx', flush: true },
      )
      update('saved', {})
    }
  }
  return code
}

async function main() {
  let active,
    closing = false
  const stop = () => active?.abort()
  const send = (data) => {
    if (process.connected)
      process.send(data, (err) => {
        if (err) stop()
      })
  }
  const window = new GameWindow(() => {
    if (!active && !closing) send({ event: 'window_closed' })
  })
  async function shutdown() {
    closing = true
    stop()
    if (active) return
    try {
      await window.close()
    } finally {
      if (process.connected) process.disconnect()
    }
  }
  const launcher = process.connected && process.argv.length === 3 && process.argv[2] === '--launcher'
  async function start(args, launcherPid) {
    if (active || closing) return
    const abort = (active = new AbortController())
    let code = 1
    try {
      code = await runBatch(args, { window, abort, emit: send, launcherPid })
    } catch (e) {
      send({ event: 'stop', reason: '無法啟動挑戰或保存紀錄。' })
      console.error(e)
    } finally {
      active = null
      if (!launcher) process.exitCode = code
      if (closing || !launcher) await shutdown()
      else send({ event: 'ended', code, retained: window.reusable })
    }
  }
  process.on('SIGINT', () => {
    void shutdown()
  })
  process.on('SIGTERM', () => {
    void shutdown()
  })
  if (!launcher) {
    await start(process.argv.slice(2))
    return
  }
  process.on('disconnect', () => {
    if (!closing) void shutdown()
  })
  process.on('message', (message) => {
    if (message === 'close') void shutdown()
    else if (message === 'stop') stop()
    else if (message?.action === 'start' && Array.isArray(message.args))
      void start(message.args, message.launcherPid)
  })
}
if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) await main()

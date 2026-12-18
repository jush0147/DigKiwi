import assert from 'node:assert/strict'
import { join } from 'node:path'
import { parseArgs } from 'node:util'
import { existsSync, writeSync, readFileSync, writeFileSync } from 'node:fs'
import { createHash, randomUUID } from 'node:crypto'
import { setTimeout as sleep } from 'node:timers/promises'
import { controller } from './keyboard.mjs'
import { race } from './controller.mjs'
import { binary, engine } from './engine.mjs'
import { reserve } from './safety.mjs'
import { runSeries, policy } from './series.mjs'
import { faultKind } from './recovery.mjs'
import { ReplayTracker, reconcile } from './result.mjs'
import { openLog, closeLog, configuration, logDir, replayUrl } from './runtime.mjs'

const { values: v } = parseArgs({
  options: {
    'one-confirmed-game': { type: 'boolean' },
    engineering: { type: 'boolean' },
    attempts: { type: 'string' },
    minutes: { type: 'string' },
    target: { type: 'string' },
    rate: { type: 'string' },
    'finish-rate': { type: 'string' },
    'reload-once': { type: 'boolean' },
    strategy: { type: 'string', default: 'flux' },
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
  process.exit(0)
}
let account, url
const strategy = v.strategy,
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
})
const { attempts } = opts
assert(!v.attempts || attempts !== 1, 'use --one-confirmed-game for single entry')
assert(existsSync(binary('sample')), '請先執行 deploy/build.ps1 建置 Windows 畫面取樣器。')
const batch = randomUUID()
let id, fd, started, index
const abort = new AbortController()
let possibleFinish = false
function log(event, data) {
  if (event === 'terminal_attempt') possibleFinish = true
  const ms = Number((performance.now() - started).toFixed(3))
  writeSync(fd, JSON.stringify({ event, ms, ...data }) + '\n')
  if (
    process.connected &&
    [
      'session',
      'profile',
      'settling',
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
    process.send(
      {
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
        replay,
        index,
        attempts,
      },
      (error) => {
        if (error) emergency()
      },
    )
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
const replays = new ReplayTracker()
let waitStart
function update(event, data) {
  if (process.connected)
    process.send({ event, id, ...data }, (e) => {
      if (e) emergency()
    })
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
    await sleep(400)
    if (page.url() !== url) return
    const { links, stage } = await page.evaluate(() => ({
      links: [...document.querySelectorAll('a[href*="/replay/"]')]
        .filter((a) => a.checkVisibility())
        .map((a) => a.href),
      stage: document.getElementById('stage')?.innerText.slice(0, 400) ?? '',
    }))
    const replay = replays.take(links)
    if (i === 0 || replay || i === 34)
      log('result_view', { stage: stage.replaceAll(account, '[profile]') })
    if (replay) {
      log('replay', { replay })
      return replay
    }
  }
}
function emergency() {
  abort.abort()
  bot?.stop()
  void context?.close().catch(() => {})
}
process.on('SIGINT', emergency)
process.on('SIGTERM', emergency)
if (process.send) {
  process.on('disconnect', emergency)
  process.on('message', (message) => {
    if (message === 'stop') emergency()
  })
}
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
let page, previous
async function play(number, entered, method, inTime) {
  const waitMs = waitStart === undefined ? 0 : Math.max(0, performance.now() - waitStart)
  waitStart = undefined
  index = number
  id = randomUUID()
  fd = openLog(logDir, id)
  started = performance.now()
  finished = possibleFinish = false
  release = undefined
  try {
    bot = engine(strategy, bound)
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
    const browser = await import('./browser.mjs')
    account = browser.account
    url = browser.url
    abort.signal.throwIfAborted()
    if (index === 1) {
      const opened = await browser.dedicated(abort.signal, (data) => log('profile', data))
      context = opened.context
      page = opened.page
    } else {
      await io.next(log)
    }
    abort.signal.throwIfAborted()
    assert(await page.evaluate(() => document.hasFocus() && !document.hidden), 'profile tab not focused')
    function debit() {
      abort.signal.throwIfAborted()
      assert(inTime(), '挑戰時間已到，未再開局。')
      assert(!release, 'duplicate game reservation')
      release = reserve(join(process.env.LOCALAPPDATA, 'DigKiwi', 'safety'), Date.now(), {
        engineering,
        strategy,
        pps,
        bound,
      })
      log('start', { mode: 'private-cheese-100', method: index === 1 ? 'single navigation' : method })
      entered()
    }
    if (index === 1 || method === 'reload') {
      const ticket = method === 'reload' ? await io.reloadReady() : null
      debit()
      if (ticket) {
        assert.deepEqual(await io.guard(':reload'), ticket, 'changed before reload')
        abort.signal.throwIfAborted()
        log('reload', { reason: 'F4 synchronization timeout', method: 'same tab' })
      }
      await browser.standby(page, method === 'reload')
      io = await controller(page, { url, account, log, signal: abort.signal, das: 133, native: true })
    }
    const first = await io.start(method === 'F4', previous, debit)
    replays.remember(await visibleLinks(page))
    log('opening', { remaining: first.remaining, garbage_rows: first.garbage_rows })
    let result = await race(io, bot, first, { pps, bound })
    finished = ['finish', 'awaiting_replay'].includes(result.status)
    if (finished) {
      const replay = await collectResult(page)
      result = reconcile(result, replay)
    }
    if (result.status === 'finish' && result.elapsed_ms > 0)
      result.pps = (result.locked * 1000) / result.elapsed_ms
    log('game', result)
    previous = result
    return result
  } catch (e) {
    if (io) log('last_visible_centres', { sample: io.diagnostic() })
    const reason = abort.signal.aborted
      ? 'emergency stop'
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
        previous = result
        return result
      } catch {
        /* Never restart if we cannot prove the correct tab still owns focus. */
      }
    }
    log('stop', { reason })
    if (possibleFinish && !finished && !abort.signal.aborted && context?.pages().length === 1)
      await collectResult(context.pages()[0]).catch(() => {})
    process.exitCode = 1
    return { status: 'error' }
  } finally {
    bot?.stop()
    log('settled', { waitMs })
    closeLog(fd, release, Date.now(), finished || possibleFinish)
    update('saved', {})
  }
}
try {
  await runSeries({
    ...opts,
    signal: abort.signal,
    play,
    guard: () => io.guard(),
    notify: (data) => {
      if (data.status === 'waiting') waitStart = performance.now()
      update('series', data)
    },
  })
} catch (e) {
  update('stop', {
    reason: abort.signal.aborted ? 'emergency stop' : '工作階段已停止，請確認焦點、專用視窗和本機紀錄。',
  })
  process.exitCode = 1
} finally {
  io?.close()
  try {
    await context?.close()
  } finally {
    if (process.connected) process.disconnect()
    // An interrupted inter-game wait has no following log to carry its
    // duration. Keep a separate receipt without altering the saved game.
    if (waitStart !== undefined && id)
      writeFileSync(
        join(logDir, id + '.jsonl.wait.json'),
        JSON.stringify({ id, batch, waitMs: Math.max(0, performance.now() - waitStart) }) + '\n',
        { flag: 'wx', flush: true },
      )
  }
}

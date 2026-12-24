// All page tests use about:blank in a temporary, disconnected Chrome context.
// The batch harness replaces navigation and uses a disposable safety ledger.
import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { EventEmitter, once } from 'node:events'
import { fork } from 'node:child_process'
import { mkdtempSync, writeFileSync, readFileSync, existsSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { GameWindow } from './window-session.mjs'
import { focusGame } from './native.mjs'
import { heldKeys } from './held-keys.mjs'
import { runBatch } from './live.mjs'
import { Desk, launchArgs } from './desk.mjs'
import { launcher } from './launcher.mjs'
import { readSpawn } from './vision.mjs'
import { drop } from './physics.mjs'
import { engine } from './engine.mjs'
const opt = { confirmed: true, strategy: 'wide', pps: 4, bound: 1, attempts: 1 }
const file = () => mkdtempSync(join(tmpdir(), 'DigKiwi-window-'))
const vector = readFileSync(new URL('./evidence/opaque-stop.jsonl', import.meta.url), 'utf8')
  .trim()
  .split('\n')
  .map(JSON.parse)
  .at(-2).sample
async function prepare(page) {
  await page.setContent(
    '<nav><span class="umd-uname">offline</span></nav><div id="ch1"><a href="/u/offline">offline</a> your private room</div><div id="lrem">100</div><div id="stage"><canvas id="holdCanvas" width=80 height=80></canvas><canvas id="myCanvas" width=200 height=400></canvas><canvas id="queueCanvas" width=80 height=300></canvas><div class="gCapt"></div></div>',
  )
  await page.evaluate((sample) => {
    for (const [id, k, w] of [
      ['myCanvas', 'board', 10],
      ['holdCanvas', 'hold', 4],
      ['queueCanvas', 'next', 4],
    ]) {
      const ctx = document.getElementById(id).getContext('2d')
      sample[k].forEach((v, i) => {
        const [r, g, b, a] = v.split(',').map(Number)
        ctx.fillStyle = 'rgba(' + [r, g, b, a / 255].join(',') + ')'
        ctx.fillRect((i % w) * 20, Math.floor(i / w) * 20, 20, 20)
      })
    }
    window.events = []
    for (const type of ['keydown', 'keyup'])
      window.addEventListener(type, (e) => {
        if (e.isTrusted) window.events.push([type, e.code])
        if (type === 'keydown' && e.code === 'F4') {
          e.preventDefault()
          const el = document.querySelector('.gCapt')
          el.innerText = 'READY'
          setTimeout(() => {
            el.innerText = ''
          }, 180)
        }
      })
  }, vector)
}
async function harness(onClosed) {
  const browser = await chromium.launch({ channel: 'chrome', headless: true, chromiumSandbox: true })
  const context = await browser.newContext({ offline: true })
  const page = await context.newPage()
  await prepare(page)
  let opens = 0,
    entries = 0
  const window = new GameWindow(onClosed),
    dir = file(),
    safetyDir = join(dir, 'safety'),
    messages = []
  const site = {
    url: page.url(),
    account: 'offline',
    dedicated: async () => {
      opens++
      return { page, context }
    },
    standby: async (page, reload, signal, onDocument) => {
      entries++
      await onDocument()
    },
  }
  const run = (overrides = {}, options = opt) =>
    runBatch(launchArgs(options), {
      window,
      dir,
      safetyDir,
      abort: new AbortController(),
      emit: (e) => messages.push(e),
      loadBrowser: async () => site,
      ...overrides,
    })
  return {
    window,
    dir,
    safetyDir,
    page,
    context,
    messages,
    run,
    site,
    counts: () => [opens, entries],
    close: async () => {
      await window.close()
      await browser.close()
    },
  }
}

test('split window handoff precedes F4 and cannot steal focus back or reserve a failed start', async () => {
  const h = await harness()
  try {
    assert.equal(await h.run(), 0)
    const calls = []
    const simulate = (...states) => ({
      launcherPid: 123,
      activate: (page, pid, signal, notify) =>
        focusGame(page, pid, signal, notify, async (game, launcher, token, activate) => {
          assert.equal(launcher, 123)
          assert.equal(token, signal)
          assert(game > 0)
          calls.push(activate)
          return states.shift()
        }),
    })
    assert.equal(await h.run(simulate('blocked')), 1)
    assert.equal(await h.run(simulate('ready', 'blocked')), 1)
    const abort = new AbortController()
    assert.equal(await h.run({
      ...simulate('waiting', 'ready'),
      abort,
      emit: e => { if (e.event === 'focus_wait') abort.abort() },
    }), 1)
    assert(abort.signal.aborted)
    assert.deepEqual(await h.page.evaluate(() => window.events), [])
    assert.equal(JSON.parse(readFileSync(join(h.safetyDir, 'starts.json'))).starts.length, 1)
    assert.equal(await h.run(simulate('waiting', 'ready')), 0)
    assert.deepEqual(calls, [true, true, false, true, true, false])
    assert.deepEqual(await h.page.evaluate(() => window.events), [['keydown','F4'],['keyup','F4']])
    assert.deepEqual(h.counts(), [1, 1])
  } finally {
    await h.close()
  }
})

test('cancel during dispatch releases only owned keys exactly once and blocks every later down', async () => {
  for (const key of ['KeyC', 'Space', 'ArrowDown', 'F4', 'ArrowLeft']) {
    const ac = new AbortController(),
      events = []
    let finish
    const keyboard = {
      down: (code) =>
        new Promise((resolve) => {
          events.push(['down', code])
          finish = resolve
        }),
      up: async (code) => {
        events.push(['up', code])
      },
    }
    const keys = heldKeys(keyboard, ac.signal)
    const action = keys.press(key)
    ac.abort()
    ac.abort()
    finish()
    await assert.rejects(action, /aborted/i)
    await keys.close()
    await keys.close()
    await assert.rejects(keys.press('F4'))
    assert.deepEqual(events, [
      ['down', key],
      ['up', key],
    ])
  }
})
test('normal end and manual restart share one tab but use new native engines, tracking, counters, strategy and logs', async () => {
  const h = await harness()
  try {
    const instances = []
    const makeEngine = (...args) => {
      const bot = engine(...args)
      instances.push(bot)
      return bot
    }
    assert.equal(await h.run({ makeEngine }), 0)
    assert(h.window.reusable)
    // No old listeners may poison the next run while the operator inspects a stopped page.
    await h.page.keyboard.press('Escape')
    await h.page.evaluate(() => window.dispatchEvent(new Event('blur')))
    assert.equal(await h.run({ makeEngine }, { ...opt, strategy: 'pivot' }), 0)
    assert.deepEqual(h.counts(), [1, 1])
    assert.equal(instances.length, 2)
    assert.notEqual(instances[0], instances[1])
    assert.deepEqual(await h.page.evaluate(() => window.events.filter((e) => e[1] === 'F4')), [
      ['keydown', 'F4'],
      ['keyup', 'F4'],
    ])
    const ids = h.messages.filter((e) => e.event === 'saved').map((e) => e.id)
    assert.equal(new Set(ids).size, 2)
    const games = ids.map((id) =>
      readFileSync(join(h.dir, id + '.jsonl'), 'utf8')
        .trim()
        .split('\n')
        .map(JSON.parse),
    )
    assert.deepEqual(
      games.map((g) => g[0].strategy),
      ['wide', 'pivot'],
    )
    assert.deepEqual(
      games.map((g) => g.find((e) => e.event === 'start').method),
      ['single navigation', 'F4'],
    )
    assert.notEqual(games[0][0].batch, games[1][0].batch)
    for (const g of games) {
      assert.equal(g[0].index, 1)
      const o = g.find((e) => e.event === 'request').observation
      assert.deepEqual([o.locked, o.hold, o.remaining, o.next.length], [0, null, 100, 5])
      assert.equal(g.find((e) => e.event === 'game').status, 'bound')
    }
    assert.equal((await new Desk({ dir: h.dir }).dispatch('init')).stats.all.starts, 2)
    assert(!existsSync(join(h.safetyDir, 'session.lock')))
    await h.window.close()
    assert(h.page.isClosed())
  } finally {
    await h.close()
  }
})
test('game Esc interrupts an outstanding decision immediately, leaves the page open and sends no delayed drop or F4', async () => {
  const h = await harness()
  try {
    let ready
    const pending = new Promise((r) => {
      ready = r
    })
    let cancel
    const run = h.run(
      {
        makeEngine: () => ({
          decide: () =>
            new Promise((_, reject) => {
              cancel = reject
              ready()
            }),
          stop() {
            cancel?.(Error('decision cancelled'))
          },
        }),
      },
      { ...opt, attempts: 3 },
    )
    await pending
    await h.page.keyboard.press('Escape')
    assert.equal(await run, 1)
    assert(h.window.reusable)
    assert(!existsSync(join(h.safetyDir, 'session.lock')))
    await sleep(280)
    assert.deepEqual(await h.page.evaluate(() => window.events.map((x) => x[1])), ['Escape', 'Escape'])
    assert.equal(h.messages.filter((e) => e.event === 'start').length, 1)
    assert.equal(await h.run(), 0)
    assert.deepEqual(h.counts(), [1, 1])
  } finally {
    await h.close()
  }
})
test('emergency during held soft drop releases the key on the original page and discards pending input', async () => {
  const h = await harness(),
    abort = new AbortController()
  try {
    await h.page.exposeFunction('stopLocalFixture', () => abort.abort())
    await h.page.evaluate(() =>
      window.addEventListener('keydown', (e) => {
        if (e.code === 'ArrowDown') void window.stopLocalFixture()
      }),
    )
    const result = await h.run({
      abort,
      runRace: async (io, bot, f) => {
        const { pose, o } = readSpawn(f)
        await io.send('SD', f, pose, drop(o.rows, pose), o.rows, false)
        await io.send('HD', f, pose, null, o.rows, false)
        throw Error('unexpected drop')
      },
    })
    assert.equal(result, 1)
    assert(abort.signal.aborted)
    await sleep(120)
    assert.deepEqual(await h.page.evaluate(() => window.events), [
      ['keydown', 'ArrowDown'],
      ['keyup', 'ArrowDown'],
    ])
    assert(h.window.reusable)
  } finally {
    await h.close()
  }
})
test('focus loss or Esc while waiting between attempts cancels the next F4, no second reservation', async () => {
  const h = await harness()
  try {
    const run = h.run(
      {
        emit: (e) => {
          h.messages.push(e)
          if (e.event === 'series' && e.status === 'waiting')
            void h.page.evaluate(() => window.dispatchEvent(new Event('blur')))
        },
      },
      { ...opt, attempts: 2, rate: 1 },
    )
    assert.equal(await run, 1)
    assert(h.window.reusable)
    assert.equal(h.messages.filter((e) => e.event === 'start').length, 1)
    assert.deepEqual(await h.page.evaluate(() => window.events), [])
    assert.equal(JSON.parse(readFileSync(join(h.safetyDir, 'starts.json'))).starts.length, 1)
    const ids = h.messages.filter((m) => m.event === 'saved').map((m) => m.id)
    assert.equal(ids.length, 2)
    assert.equal(ids[0], ids[1])
    assert(existsSync(join(h.dir, ids[0] + '.jsonl.wait.json')))
    assert.equal(new Desk({ dir: h.dir }).records().length, 1)
  } finally {
    await h.close()
  }
})
test('wrong room or extra page prevents reuse without another navigation or key', async () => {
  const h = await harness()
  try {
    assert.equal(await h.run(), 0)
    const other = await h.context.newPage()
    assert.equal(await h.run(), 1)
    await other.close()
    await h.page.locator('#ch1').evaluate((el) => (el.textContent = 'public'))
    assert.equal(await h.run(), 1)
    assert.deepEqual(h.counts(), [1, 1])
    assert.deepEqual(await h.page.evaluate(() => window.events), [])
    assert.equal(h.messages.filter((e) => e.event === 'start').length, 1)
  } finally {
    await h.close()
  }
})
test('recovered sample and last failed frame remain viewable locally after the challenge', async () => {
  const h = await harness()
  let app
  try {
    assert.equal(
      await h.run({
        runRace: async (io) => {
          io.log('request', {
            observation: { current: 'S', hold: null, next: ['I', 'L', 'J', 'T', 'Z'] },
          })
          io.log('incident', { reason: 'missed shift', key: 'Left' })
          throw Error('no safe route')
        },
      }),
      0,
    )
    assert(h.window.reusable)
    assert(!h.messages.some((m) => 'sample' in m))
    app = await launcher({
      headless: true,
      services: { dir: h.dir, launch: () => assert.fail('unexpected game') },
    })
    const p = app.page
    await p.selectOption('#filter', 'snapshots')
    await p.getByText('異常畫面', { exact: true }).filter({ visible: true }).click({ timeout: 4000 })
    await p.waitForSelector('#scene[open]')
    assert.equal(await p.innerText('#sceneIndex'), '1 / 2')
    assert.match(await p.innerText('#sceneNote'), /missed shift/)
    await p.click('#nextFrame')
    assert.equal(await p.innerText('#sceneIndex'), '2 / 2')
    assert(
      await p
        .locator('#frame')
        .evaluate((el) => el.getContext('2d').getImageData(181, 785, 1, 1).data[3] === 255),
    )
  } finally {
    await app?.ctx.close()
    await h.close()
  }
})
test('launcher worker remains idle after stop, can be reused, and shuts down once on close', async () => {
  const dir = file(),
    messages = [],
    updates = []
  writeFileSync(join(dir, 'account.txt'), 'offline')
  const host = Object.assign(new EventEmitter(), {
    connected: true,
    send(m) {
      messages.push(m)
      if (m === 'close') queueMicrotask(() => host.emit('exit', 0))
    },
  })
  let launches = 0
  const desk = new Desk({
    dir,
    workerFactory: () => {
      launches++
      return host
    },
    onUpdate: (e) => updates.push(e),
  })
  for (let i = 0; i < 3; i++) {
    await desk.dispatch('start', opt)
    assert(desk.active)
    desk.stop()
    desk.stop()
    assert(desk.active)
    host.emit('message', { event: 'ended', code: 1, retained: true })
    assert(!desk.active)
    assert.equal(host.listenerCount('message'), 1) // idle window notifications only
    assert.equal((await desk.dispatch('init')).retained, true)
  }
  assert.equal(launches, 1)
  host.emit('message', { event: 'window_closed' })
  assert.equal((await desk.dispatch('init')).retained, false)
  assert.equal(updates.at(-1).event, 'window_closed')
  await desk.close()
  assert.equal(host.listenerCount('message'), 0)
  await desk.close()
  assert.equal(messages.filter((x) => x === 'close').length, 1)
  assert.equal(messages.filter((x) => x === 'stop').length, 3)
})
test('real launcher IPC worker stays disarmed with no flags across two commands and exits on close', async () => {
  const worker = fork(join(import.meta.dirname, 'live.mjs'), ['--launcher'], {
    windowsHide: true,
    stdio: ['ignore', 'ignore', 'ignore', 'ipc'],
    execArgv: [],
  })
  try {
    for (let i = 0; i < 2; i++) {
      const done = once(worker, 'message')
      worker.send({ action: 'start', args: [] })
      assert.deepEqual((await done)[0], { event: 'ended', code: 0, retained: false })
    }
  } finally {
    const exit = once(worker, 'exit')
    worker.send('close')
    await exit
  }
})

test('Esc during room initialization interrupts before the first sample or any action', async () => {
  const h = await harness()
  try {
    h.site.standby = async (page, reload, signal, onDocument) => {
      await onDocument()
      await page.keyboard.press('Escape')
      await sleep(500, undefined, { signal })
    }
    assert.equal(await h.run(), 1)
    assert(h.window.reusable)
    assert(!h.messages.some((m) => m.event === 'opening'))
    assert(h.messages.some((m) => m.event === 'stop' && m.reason === 'emergency stop'))
    assert.deepEqual(await h.page.evaluate(() => window.events.map((x) => x[1])), ['Escape', 'Escape'])
  } finally {
    await h.close()
  }
})
test('Esc during pacing cancels a scheduled drop and stale callbacks cannot touch the next batch', async () => {
  const h = await harness()
  try {
    let delayed
    const result = await h.run(
      {
        runRace: async (io) => {
          delayed = () => io.send('HD')
          const escape = h.page.keyboard.press('Escape')
          try {
            await io.sleep(300)
            await delayed()
          } finally {
            await escape
          }
        },
      },
      { ...opt, attempts: 2 },
    )
    assert.equal(result, 1)
    assert.equal(await h.run(), 0)
    await assert.rejects(delayed)
    assert.deepEqual(await h.page.evaluate(() => window.events.map((x) => x[1])), [
      'Escape',
      'Escape',
      'F4',
      'F4',
    ])
  } finally {
    await h.close()
  }
})
test('cancel collecting a replay keeps a verified finish and goal state, never promotes a pending result', async () => {
  for (const status of ['finish', 'awaiting_replay']) {
    const h = await harness()
    try {
      const runRace = async (io) => {
        io.log('terminal_attempt', { remaining: 1 })
        await h.page.keyboard.press('Escape')
        return status === 'finish'
          ? { status, locked: 167, elapsed_ms: 45329, remaining: 0 }
          : { status, candidate: 167, elapsed_ms: 45329 }
      }
      assert.equal(await h.run({ runRace }, { ...opt, attempts: 4, target: 170 }), 1)
      const { history, stats } = await new Desk({ dir: h.dir }).dispatch('init')
      assert.equal(history.length, 1)
      assert.equal(history[0].status, status)
      assert.equal(stats.all.finishes, Number(status === 'finish'))
      assert.equal(h.window.previous.status, status === 'finish' ? 'finish' : 'operation')
      assert(!('locked' in h.window.previous))
      assert.equal(await h.page.evaluate(() => window.events.some((x) => x[1] === 'F4')), false)
    } finally {
      await h.close()
    }
  }
})
test('release failure locks out reuse and cannot be retried as a new down', async () => {
  const calls = []
  const keys = heldKeys(
    {
      down: async (k) => calls.push(k),
      up: async () => {
        throw Error('lost target')
      },
    },
    new AbortController().signal,
  )
  await assert.rejects(keys.press('KeyC'), /lost target/)
  await assert.rejects(keys.press('Space'), /disarmed/)
  await assert.rejects(keys.close(), /key release failed/)
  assert.deepEqual(calls, ['KeyC'])
})

test('retained launcher supports changing strategy, fresh counters and explicit window release', async () => {
  const dir = file(),
    commands = []
  writeFileSync(join(dir, 'account.txt'), 'offline')
  const host = Object.assign(new EventEmitter(), {
    connected: true,
    send(m) {
      commands.push(m)
      if (m === 'stop')
        queueMicrotask(() => host.emit('message', { event: 'ended', code: 1, retained: true }))
      if (m === 'close') queueMicrotask(() => host.emit('exit', 0))
    },
  })
  const app = await launcher({ headless: true, services: { dir, workerFactory: () => host } })
  const p = app.page
  try {
    // First use the default, then switch to Convert in the retained window.
    await p.click('#start')
    await p.waitForSelector('#stop')
    host.emit('message', { event: 'lock', remaining: 32, locked: 109, keys: 489, pps: 3.7 })
    await p.waitForFunction(() => document.querySelector('#locked').textContent === '109')
    await p.keyboard.press('Escape')
    await p.waitForSelector('#parked')
    await p.click('[data-s="convert"]')
    await p.click('#start')
    await p.waitForSelector('#stop')
    for (const id of ['locked', 'keys', 'cleared']) assert.equal(await p.innerText('#' + id), '0')
    await p.click('#stop')
    await p.waitForSelector('#parked')
    await p.click('#release')
    await p.waitForSelector('#start')
    assert.equal(await p.isVisible('#parked'), false)
    assert.equal(commands.filter((c) => c === 'close').length, 1)
    assert.equal(commands.filter((c) => c === 'stop').length, 2)
    assert.deepEqual(
      commands.filter((c) => c.action === 'start').map((c) => c.args[c.args.indexOf('--strategy') + 1]),
      ['wide_v2_48_net', 'convert'],
    )
    assert.deepEqual(commands[0].args, ['--one-confirmed-game', '--strategy', 'wide_v2_48_net', '--pps', '4'])
    assert.equal(readFileSync(join(dir, 'account.txt'), 'utf8'), 'offline')
  } finally {
    await app.ctx.close()
    await app.desk.close()
  }
})
test('goal reached keeps the verified window and replay, same page uses F4 for the next manual start', async () => {
  const h = await harness()
  try {
    const runRace = async (io) => {
      io.log('terminal_attempt', { remaining: 1 })
      await h.page.evaluate(() => {
        document
          .querySelector('#stage')
          .insertAdjacentHTML(
            'beforeend',
            '<a href="https://jstris.jezevec10.com/replay/123">Replay</a>',
          )
        document.querySelector('#lrem').textContent = '0'
        window.addEventListener('keydown', (e) => {
          if (e.code === 'F4') document.querySelector('#lrem').textContent = '100'
        })
      })
      return { status: 'finish', locked: 167, remaining: 0, elapsed_ms: 45329 }
    }
    assert.equal(await h.run({ runRace }, { ...opt, bound: null, attempts: 5, target: 170 }), 0)
    assert(h.window.reusable)
    assert.equal(h.messages.filter((e) => e.event === 'start').length, 1)
    assert.equal(await h.run(), 0)
    assert.deepEqual(h.counts(), [1, 1])
    const { stats } = await new Desk({ dir: h.dir }).dispatch('init')
    assert.equal(stats.all.starts, 2)
    assert.equal(stats.all.finishes, 1)
    assert.equal(stats.all.best.locked, 167)
    assert.match(stats.all.best.replay, /123$/)
    assert.equal(h.window.replays.take([stats.all.best.replay]), undefined)
  } finally {
    await h.close()
  }
})
test('Combo stops two native attempts with one F4, no piece inputs, and separate proof logs', async () => {
  const h = await harness()
  try {
    assert.equal(await h.run({}, { ...opt, strategy: 'wide_v2', attempts: 2, rate: 12, bound: 115 }), 0)
    const games = h.messages.filter((e) => e.event === 'game')
    assert.equal(games.length, 2)
    for (const game of games) {
      assert.equal(game.status, 'bound')
      assert.equal(game.combo, true)
      const events = readFileSync(join(h.dir, game.id + '.jsonl'), 'utf8').trim().split('\n').map(JSON.parse)
      const stop = events.find((e) => e.event === 'game')
      assert.deepEqual(stop.combo, { target: 115, supply_upper: 100 })
      assert.equal(stop.upper, 99)
      assert.equal(stop.remaining, 100)
      assert(!events.some((e) => ['input', 'suggestion', 'lock'].includes(e.event)))
    }
    assert(!existsSync(join(h.safetyDir, 'session.lock')))
    assert.deepEqual(await h.page.evaluate(() => window.events), [
      ['keydown', 'F4'],
      ['keyup', 'F4'],
    ])
    const { stats } = await new Desk({ dir: h.dir }).dispatch('init')
    assert.deepEqual([stats.all.starts, stats.all.bound, stats.all.combo], [2, 2, 2])
  } finally {
    await h.close()
  }
})

test('both new engines obey Bound, release the lock and switch using just one trusted F4', async () => {
  const h = await harness()
  try {
    for (const strategy of ['wide_v2', 'convert']) {
      assert.equal(await h.run({}, { ...opt, strategy }), 0)
      assert.equal(h.messages.filter((m) => m.event === 'game').at(-1).status, 'bound')
      assert(!existsSync(join(h.safetyDir, 'session.lock')))
    }
    assert.deepEqual(await h.page.evaluate(() => window.events), [
      ['keydown', 'F4'],
      ['keyup', 'F4'],
    ])
    assert.deepEqual(h.counts(), [1, 1])
    const { stats } = await new Desk({ dir: h.dir }).dispatch('init')
    assert.deepEqual([stats.wide.starts, stats.wide_v2.bound, stats.convert.bound], [0, 1, 1])
    assert.equal(stats.all.combo, 0)
  } finally {
    await h.close()
  }
})
test('closing the idle dedicated browser directly clears the retained indicator without an entry', async () => {
  let closed = 0
  const h = await harness(() => closed++)
  try {
    assert.equal(await h.run(), 0)
    await h.context.close()
    assert.equal(closed, 1)
    assert(!h.window.reusable)
    assert.deepEqual(h.counts(), [1, 1])
    assert.equal(new Desk({ dir: h.dir }).records().length, 1)
  } finally {
    await h.close()
  }
})

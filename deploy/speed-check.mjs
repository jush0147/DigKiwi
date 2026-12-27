// Offline timing harness for Windows and Linux on X11. A disposable local page advances a
// precomputed reference trace on the expected trusted keystrokes only.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { chromium } from 'playwright-core'
import { controller } from './keyboard.mjs'
import { race } from './controller.mjs'
import { engine, binary, player, strategies } from './engine.mjs'
import { move, spawn, cells, drop, afterHold } from './physics.mjs'
import { pairedTrace } from './v2-fixture.mjs'
import { palette, readSpawn } from './vision.mjs'
function picture(board, pose = spawn(board.rows, board.current)) {
  const marks = []
  for (const [y, v] of board.rows.entries())
    for (let x = 0; x < 10; x++)
      if (v & (1 << x)) marks.push(['board', x, 19 - y, y < board.garbage_rows ? 'G' : 'J', 1])
  for (const [y, x] of cells(drop(board.rows, pose))) marks.push(['board', x, 19 - y, pose.piece, 0.5])
  for (const [y, x] of cells(pose)) if (y < 20) marks.push(['board', x, 19 - y, pose.piece, 1])
  for (const [i, p] of [board.hold, ...board.next].entries())
    if (p) {
      const points = cells(spawn([], p)),
        top = Math.max(...points.map(([y]) => y))
      for (const [y, x] of points)
        marks.push([i ? 'next' : 'hold', x - 3, 1 + Math.max(i - 1, 0) * 3 + top - y, p, 1])
    }
  return { marks, remaining: board.remaining }
}

const strategy = process.argv[3] ?? 'flux'
assert(strategies.includes(strategy))
const prefix = process.argv.includes('--prefix')
const paired = process.argv.includes('--paired')
// A paired game in a real window, read from the desktop and not from the page.
const native = process.argv.includes('--native')
assert(!paired || !prefix, 'choose a prefix or a paired game')
const turns = paired
  ? pairedTrace(strategy)
  : execFileSync(
      binary('play'),
      [
        ...player(strategy),
        '--uniform',
        '--seed',
        '15818451016100473251',
        '--trace',
        ...(prefix ? ['--limit', '26'] : []),
      ],
      { encoding: 'utf8', windowsHide: true },
    )
      .trim()
      .split(/\r?\n/)
      .map(JSON.parse)
const n = paired ? turns.length : prefix ? 25 : 159
if (!paired) assert.equal(turns.pop().pieces, prefix ? n + 1 : n)
const frames = [picture(turns[0].observation)],
  commands = []
for (const [i, { observation: o, decision: d }] of turns.entries()) {
  if (i === n) break
  let p = spawn(o.rows, o.current),
    hold = o.hold,
    next = o.next
  const later = turns[i + 1]?.observation
  for (const key of d.inputs) {
    commands.push(
      {
        Right: 'ArrowRight',
        Left: 'ArrowLeft',
        Hold: 'KeyC',
        CW: 'ArrowUp',
        CCW: 'KeyZ',
        Rot180: 'KeyA',
        SD: 'ArrowDown',
        HD: 'Space',
      }[key],
    )
    if (key === 'Hold') {
      const q = afterHold(o, true)
      hold = q.hold
      next = q.queue.length === 5 ? q.queue : [...q.queue, later.next[3]]
    }
    p = move(o, p, key)
    frames.push(
      key === 'HD'
        ? later
          ? picture(later)
          : { marks: [], remaining: 0 }
        : picture({ ...o, hold, next }, p),
    )
  }
}
const headless = (prefix || paired) && !native
const b = await chromium.launch({
  channel: 'chrome',
  headless,
  chromiumSandbox: true,
  args: ['--start-maximized'],
})
try {
  const page = await b.newPage({ viewport: headless ? { width: 1050, height: 640 } : null })
  await page.context().setOffline(true)
  await page.setContent(
    '<style>body{background:black;color:white;margin:0;height:1600px}#stage{display:flex;gap:12px;margin:110px auto 0;width:392px}canvas{display:block}section{position:relative}section canvas+canvas{position:absolute;top:0;left:0}</style><nav><span class="umd-uname">offline</span></nav><div id="ch1"><a href="/u/offline">offline</a> your private room • OFFLINE DISPLAY TEST</div><div id="lrem">100</div><div id="stage"></div>',
  )
  await page.evaluate(
    ({ frames, palette, commands, prefix, headless }) => {
      const layers = {}
      for (const [key, id, w, h] of [
        ['hold', 'holdCanvas', 4, 4],
        ['board', 'myCanvas', 10, 20],
        ['next', 'queueCanvas', 4, 15],
      ]) {
        const group = document.createElement('section')
        document.getElementById('stage').append(group)
        for (const visible of headless ? [true] : [true, false]) {
          const c = document.createElement('canvas')
          c.width = w * 20
          c.height = h * 20
          if (visible) layers[key] = c.getContext('2d')
          if (!visible || headless) c.id = id
          group.append(c)
        }
      }
      let i = 0
      function show() {
        const f = frames[i]
        document.getElementById('lrem').textContent = String(f.remaining)
        for (const ctx of Object.values(layers)) ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height)
        for (const [part, x, y, p, a] of f.marks) {
          const ctx = layers[part]
          ctx.fillStyle = 'rgba(' + palette[p].join(',') + ',' + a + ')'
          ctx.fillRect(x * 20, y * 20, 20, 20)
        }
      }
      show()

      const caption = document.createElement('div')
      caption.className = 'gCapt'
      caption.style.position = 'absolute'
      caption.style.top = '0px'
      document.getElementById('stage').append(caption)
      window.restarts = 0
      window.addEventListener('keydown', (e) => {
        e.preventDefault()
        if (!e.isTrusted) return
        if (e.code === 'F4') {
          window.restarts++
          caption.textContent = 'READY'
          i = 0
          show()
          setTimeout(() => {
            caption.textContent = ''
          }, 400)
          return
        }
        if (commands[i] !== e.code) return
        i++
        show()
        if (!prefix && i === commands.length) caption.textContent = 'FINISH!'
      })
    },
    { frames, palette, commands, prefix, headless },
  )
  await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
  const log = [],
    signal = new AbortController().signal
  const record = (event, d) => log.push({ event, ...d })
  const io = await controller(page, {
    url: page.url(),
    account: 'offline',
    signal,
    log: record,
    das: 133,
    native: !headless,
  })
  try {
    const first = await io.start()
    assert.deepEqual(readSpawn(first).o, turns[0].observation)
    await io.next(record)
    const second = await io.start(true, { status: 'bound' })
    assert.equal(await page.evaluate(() => window.restarts), 1)
    assert.deepEqual(readSpawn(second).o, turns[0].observation)
    const pps = Number(process.argv[2] ?? 4)
    const bot = engine(strategy)
    const done = Error('end of prefix')
    const start = performance.now()
    let res
    try {
      res = await race(
        io,
        {
          decide(o, ms) {
            if (prefix && o.locked === n) throw done
            if (paired) assert.deepEqual(o, turns[o.locked].observation)
            return bot.decide(o, ms).then((decision) => {
              if (paired) assert.deepEqual(decision, turns[o.locked].decision)
              return decision
            })
          },
          stop: () => bot.stop(),
        },
        second,
        { pps },
      )
    } catch (e) {
      if (e !== done) throw e
      const lock = log.findLast((e) => e.event === 'lock')
      assert.equal(lock.locked, n)
      res = { status: 'prefix', locked: n, keys: lock.keys, elapsed_ms: performance.now() - start }
    }
    const hd = log.filter((e) => e.event === 'input' && e.key === 'HD')
    const gaps = hd.slice(1).map((e, i) => e.at - hd[i].at)
    if (process.argv.includes('--parts')) {
      // Where the time of every piece goes.
      const parts = []
      let last
      for (const [i, h] of hd.entries()) {
        const turn = log.filter((e) => e.turn === h.turn && e.event === 'input')
        const spawnAt = log.find((e) => e.event === 'request' && e.observation?.locked === h.turn)
        const think = log.find((e) => e.event === 'decision' && e.turn === h.turn)
        if (last) parts.push({ gap: h.at - last, keys: turn.length, first: turn[0].at - last, think: think.decision_ms, moving: h.at - turn[0].at })
        last = h.at
      }
      const mean = (v) => +(v.reduce((a, b) => a + b, 0) / v.length).toFixed(1)
      const by = {}
      for (const p of parts) (by[Math.min(p.keys, 9)] ??= []).push(p)
      for (const [k, v] of Object.entries(by)) console.log('keys', k, 'pieces', v.length, 'gap', mean(v.map((p) => p.gap)), 'first key after', mean(v.map((p) => p.first)), 'thinking', mean(v.map((p) => p.think)), 'over 252 ms', v.filter((p) => p.gap > 252).length)
      const acks = {}
      let key
      for (const e of log) { if (e.event === 'input') key = e.key; if (e.event === 'key_ack') (acks[e.burst ? e.burst + ' at once' : key] ??= []).push(e.elapsed_ms) }
      console.log(Object.entries(acks).map(([k, v]) => k + ' ' + mean(v) + ' x' + v.length).join(', '))
    }
    assert.equal(res.keys, prefix || paired ? commands.length : 729)
    assert.equal(hd.length, n)
    assert.equal(res.status, prefix ? 'prefix' : 'finish')
    assert(Math.min(...gaps) >= 1000 / pps)
    console.log(
      JSON.stringify({
        offline: true,
        strategy,
        synthetic: true,
        paired,
        restarts: 1,
        ...res,
        pps: (n * 1000) / res.elapsed_ms,
        minGap: Math.min(...gaps),
        bursts: log.filter((e) => e.burst > 1).length,
        incidents: log.filter((e) => e.event === 'incident').length,
        keyP50: log
          .filter((e) => e.event === 'key_ack')
          .map((e) => e.elapsed_ms)
          .sort((a, b) => a - b)
          .filter((_, i, v) => i === v.length >> 1)[0],
      }),
    )
  } catch (e) {
    console.log(
      'last lock',
      log.findLast((x) => x.event === 'lock')?.locked,
      'last input',
      log.findLast((x) => x.event === 'input')?.key,
    )
    throw e
  } finally {
    await io.close()
  }
} finally {
  await b.close()
}

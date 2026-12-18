// Disconnected Chrome exercise. Paint fixed test vectors, never navigate to a site.
// The terminal frame here is synthetic. There was no observed 19th lock.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { chromium } from 'playwright-core'
import { controller } from './keyboard.mjs'
import { move, spawn, cells, drop, plan, predict } from './physics.mjs'
import { palette, track, readSpawn } from './vision.mjs'
import { setTimeout as sleep } from 'node:timers/promises'

const events = readFileSync(new URL('./evidence/ground-stop.jsonl', import.meta.url), 'utf8')
  .trim()
  .split('\n')
  .map(JSON.parse)
const requests = events.filter((e) => e.event === 'request').map((e) => e.observation)
const o = requests.at(-1),
  d = events.filter((e) => e.event === 'decision').at(-1).decision
const predicted = predict(o, plan(o, d))
assert.equal(o.locked, 18)
assert.equal(predicted.refill, 0)
const after = {
  ...o,
  current: o.next[0],
  next: [...o.next.slice(1), 'T'],
  rows: predicted.expected,
  locked: 19,
}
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
let pose = spawn(o.rows, o.current)
const frames = [picture(requests[0]), picture(o)]
for (const key of d.inputs) {
  pose = move(o, pose, key)
  frames.push(key === 'HD' ? picture(after) : picture(o, pose))
}
const headless = !process.argv.includes('--window')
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
    '<style>body{background:black;color:white;margin:0;height:1600px}#stage{display:flex;gap:12px;margin:110px auto 0;width:392px}canvas{display:block}section{position:relative}section canvas+canvas{position:absolute;top:0;left:0}</style><nav><span class="umd-uname">offline</span></nav><div id="ch1"><a href="/u/offline">offline</a> your private room • OFFLINE CHECK ONLY</div><div id="lrem">100</div><div id="stage"></div>',
  )
  await page.evaluate(
    ({ frames, palette }) => {
      const layers = {}
      for (const [key, id, w, h] of [
        ['hold', 'holdCanvas', 4, 4],
        ['board', 'myCanvas', 10, 20],
        ['next', 'queueCanvas', 4, 15],
      ]) {
        const group = document.createElement('section')
        document.getElementById('stage').append(group)
        for (const visible of [true, false]) {
          const c = document.createElement('canvas')
          c.width = w * 20
          c.height = h * 20
          if (visible) layers[key] = c.getContext('2d')
          else c.id = id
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
      window.resetVector = () => {
        i = 1
        show()
      }
      window.addEventListener('keydown', (e) => {
        e.preventDefault()
        if (
          !e.isTrusted ||
          e.code !==
            ['ArrowDown', 'ArrowRight', 'ArrowRight', 'KeyZ', 'ArrowRight', 'KeyZ', 'Space'][i - 1]
        )
          return
        i++
        show()
      })
    },
    { frames, palette },
  )
  await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
  const io = await controller(page, {
    url: page.url(),
    account: 'offline',
    signal: new AbortController().signal,
    log() {},
    das: 133,
    native: process.argv.includes('--native'),
  })
  assert.deepEqual(readSpawn(await io.start()).o, requests[0])
  const samples = []
  for (let n = 0; n < 10; n++) {
    await page.evaluate(() => window.resetVector())
    await sleep(500)
    let frame = await io.read(),
      p = spawn(o.rows, o.current),
      ground
    track(frame, o.rows, p)
    const ms = []
    for (const [i, key] of d.inputs.entries()) {
      plan(o, d, p, i)
      const target = move(o, p, key)
      const t = performance.now()
      if (key === 'HD') samples.push({ ground_ms: +(t - ground).toFixed(2), key_ms: ms })
      const next = await io.send(key, frame, p, target, o.rows, false)
      if (key === 'HD') {
        assert.deepEqual(readSpawn(next, predicted, o.next).o, after)
      } else {
        assert.equal(next.remaining, o.remaining)
        assert.equal(next.hold, o.hold)
        assert.deepEqual(next.next, o.next)
        p = track(next, o.rows, target)
        ground ??= performance.now()
      }
      ms.push(+(performance.now() - t).toFixed(2))
      frame = next
    }
  }
  console.log(
    JSON.stringify({
      offline: true,
      headless,
      within350: samples.filter((s) => s.ground_ms < 350).length,
      samples,
    }),
  )
} finally {
  await b.close()
}

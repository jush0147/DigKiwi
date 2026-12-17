// Test against actual Chrome on a disconnected synthetic page. No site traffic.
import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { controller } from './keyboard.mjs'
import { pixels } from './pixels.mjs'
import { compositor } from './composite.mjs'
import { decode, readSpawn, palette } from './vision.mjs'
import { readFileSync } from 'node:fs'
import { spawn, drop, cells } from './physics.mjs'
const opening = JSON.parse(readFileSync(new URL('../docs/opening.jsonl', import.meta.url), 'utf8'))
test('real Chrome 2D sample, initial spawn, trusted keydown/up, emergency stop and no re-arm', async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true, chromiumSandbox: true })
  try {
    const page = await browser.newPage()
    await page.context().setOffline(true)
    await page.setContent(
      '<nav><span class="umd-uname">test</span></nav><div id="ch1"><a href="/u/test">test</a> your private room</div><div id="stage"><canvas id="myCanvas" width="248" height="480"></canvas><canvas id="holdCanvas" width="96" height="96"></canvas><canvas id="queueCanvas" width="96" height="360"></canvas></div><div id="lrem">100</div>',
    )
    await page.addStyleTag({
      content:
        'body{background:black;height:1400px}#stage{display:flex;align-items:flex-start;gap:12px;margin-top:140px}#holdCanvas{order:-1}',
    })
    await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
    const piece = spawn(opening.rows, opening.current)
    const active = cells(piece),
      ghost = cells(drop(opening.rows, piece))
    const previews = opening.next.map((p) => cells(spawn([], p)))
    await page.evaluate(
      ({ palette, opening, active, ghost, previews }) => {
        function draw(id, x, y, p, a = 1) {
          const c = document.getElementById(id).getContext('2d')
          c.fillStyle = 'rgba(' + palette[p].join(',') + ',' + a + ')'
          c.fillRect(x * 24, y * 24, 24, 24)
        }
        opening.rows.forEach((mask, y) => {
          for (let x = 0; x < 10; x++) if (mask & (1 << x)) draw('myCanvas', x, 19 - y, 'G')
        })
        active.forEach(([y, x]) => draw('myCanvas', x, 19 - y, 'T'))
        ghost.forEach(([y, x]) => draw('myCanvas', x, 19 - y, 'T', 0.5))
        previews.forEach((points, i) =>
          points.forEach(([y, x]) => draw('queueCanvas', x - 3, 3 * i + 21 - y, opening.next[i])),
        )
        window.seen = []
        for (const event of ['keydown', 'keyup'])
          window.addEventListener(event, (e) => window.seen.push([event, e.code, e.isTrusted]))
      },
      { palette, opening, active, ghost, previews },
    )
    const io = await controller(page, {
      url: page.url(),
      account: 'test',
      signal: new AbortController().signal,
      log() {},
      das: 133,
    })
    const f = await io.start()
    assert.deepEqual(readSpawn(f).o, opening)
    const sample = await compositor(page)
    assert.deepEqual(decode(await sample(), 100), f)
    // Rebuild the third field sample solely from its allowed centre colours.
    // The captured S projection is opaque. Both sampling paths must agree.
    const vector = readFileSync(new URL('./evidence/opaque-stop.jsonl', import.meta.url), 'utf8')
      .trim()
      .split('\n')
      .map(JSON.parse)
      .at(-2).sample
    const original = await page.evaluate(pixels)
    const paint = (vector) => {
      for (const [id, part, w] of [
        ['myCanvas', 'board', 10],
        ['holdCanvas', 'hold', 4],
        ['queueCanvas', 'next', 4],
      ]) {
        const c = document.getElementById(id),
          ctx = c.getContext('2d')
        ctx.clearRect(0, 0, c.width, c.height)
        vector[part].forEach((rgba, i) => {
          const [r, g, b, a] = rgba.split(',').map(Number)
          ctx.fillStyle = 'rgba(' + [r, g, b, a / 255].join(',') + ')'
          ctx.fillRect((i % w) * 24, Math.floor(i / w) * 24, 24, 24)
        })
      }
    }
    await page.evaluate(paint, vector)
    const probe = await controller(page, {
      url: page.url(),
      account: 'test',
      signal: new AbortController().signal,
      log() {},
      das: 133,
    })
    const sampled = await probe.start()
    assert.deepEqual(sampled, decode(vector, 100))
    assert.deepEqual(decode(await sample(), 100), sampled)
    await page.evaluate(paint, original)
    await assert.rejects(io.start())
    await assert.rejects(
      io.send('Left', f, piece, null, opening.rows, false),
      /no visual acknowledgement/,
    )
    assert.deepEqual(await page.evaluate(() => window.seen), [
      ['keydown', 'ArrowLeft', true],
      ['keyup', 'ArrowLeft', true],
    ])
    await page.keyboard.press('Escape')
    await assert.rejects(io.guard(), /manual key/)
    // Emulate a discarded backing buffer while the displayed pixels remain intact.
    // Only the test page is modified. No equivalent substitution exists in live code.
    await page.evaluate(() => {
      for (const canvas of document.querySelectorAll('canvas')) {
        canvas.style.backgroundImage = 'url(' + canvas.toDataURL() + ')'
        canvas.getContext('2d').clearRect(0, 0, canvas.width, canvas.height)
      }
    })
    const events = []
    const recovery = await controller(page, {
      url: page.url(),
      account: 'test',
      signal: new AbortController().signal,
      log: (event) => events.push(event),
      das: 133,
    })
    assert.deepEqual(readSpawn(await recovery.start()).o, opening)
    assert(events.includes('capture'))
    await assert.rejects(
      recovery.send('Right', f, piece, null, opening.rows, false, 0),
      /before dispatch/,
    )
    assert.equal(
      await page.evaluate(() => window.seen.filter(([, code]) => code === 'ArrowRight').length),
      0,
    )
    await page.evaluate(() => window.dispatchEvent(new Event('blur')))
    await assert.rejects(recovery.guard(), /blur/)
    await page.locator('#queueCanvas').evaluate((e) => (e.height += 72))
    await assert.rejects(page.evaluate(pixels), /geometry/)
  } finally {
    await browser.close()
  }
})

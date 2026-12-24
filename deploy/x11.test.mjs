// Offline windows on the local X11 display. No website, account or key press.
import test from 'node:test'
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { setTimeout as sleep } from 'node:timers/promises'
import { chromium } from 'playwright-core'
import { binary } from './engine.mjs'
import { chromePid, foreground, windowsSampler } from './native.mjs'
import { pixels } from './pixels.mjs'
import { palette } from './vision.mjs'

const skip =
  process.platform !== 'linux' ? 'Linux only'
  : !process.env.DISPLAY ? 'no X11 display'
  : !existsSync(binary('sample')) ? 'sampler not built'
  : false
const signal = new AbortController().signal
const open = (...args) =>
  chromium.launchPersistentContext('', {
    channel: 'chrome',
    headless: false,
    viewport: null,
    offline: true,
    chromiumSandbox: true,
    args: ['--mute-audio', ...args],
  })
async function game() {
  const ctx = await open('--start-maximized')
  const page = ctx.pages()[0]
  await page.setContent(
    '<div style="display:flex;align-items:flex-start;gap:10px"><canvas id="holdCanvas" width=80 height=80></canvas><canvas id="myCanvas" width=200 height=400></canvas><canvas id="queueCanvas" width=80 height=300></canvas></div>',
  )
  // Game colours in an order that does not repeat, so a shifted grid cannot pass.
  await page.evaluate((colours) => {
    let n = 0
    for (const c of document.querySelectorAll('canvas'))
      for (let i = 0; i < c.height / 20; i++)
        for (let j = 0; j < c.width / 20; j++, n++) {
          const ctx = c.getContext('2d')
          ctx.fillStyle = `rgb(${colours[(n * n + (n >> 3)) % colours.length].join(',')})`
          ctx.fillRect(j * 20, i * 20, 20, 20)
        }
  }, Object.values(palette))
  await sleep(300)
  return { ctx, page, pid: await chromePid(page) }
}
/** Waits for a state that the desktop reaches in its own time. */
async function until(want, probe) {
  let got
  for (let i = 0; i < 30; i++) {
    if ((got = await probe()) === want) return
    await sleep(100)
  }
  assert.equal(got, want)
}

test('the desktop shows what the page drew, and another window in front stops sampling', { skip, timeout: 40000 }, async () => {
  const { ctx, page, pid } = await game()
  let other
  try {
    await until('ready', () => foreground(pid, 0, signal))
    const sample = await windowsSampler(page)
    const direct = await page.evaluate(pixels)
    const seen = await sample()
    for (const key of ['board', 'hold', 'next']) assert.deepEqual(seen[key], direct[key], key)
    other = await open('--app=about:blank', '--window-size=700,600', '--window-position=0,0')
    const launcher = await chromePid(other.pages()[0])
    await until('ready', () => foreground(launcher, 0, signal))
    await assert.rejects(sample(), /focus or viewport changed|obscured canvas/)
    await assert.rejects(sample(), /focus or viewport changed|obscured canvas/, 'a stopped sampler stays stopped')
    // Only the launcher may hand the foreground over, and only when asked to.
    assert.equal(await foreground(pid, 0, signal), 'blocked')
    assert.equal(await foreground(pid, pid, signal), 'blocked')
    assert.equal(await foreground(pid, launcher, signal), 'waiting')
    assert.equal(await foreground(pid, launcher, signal), 'waiting', 'asking changes nothing')
    await foreground(pid, launcher, signal, true)
    await until('ready', () => foreground(pid, launcher, signal))
    const again = await windowsSampler(page)
    assert.deepEqual((await again()).board, direct.board)
    again.close()
  } finally {
    await other?.close()
    await ctx.close()
  }
})
test('a second game window is ambiguous and never chosen', { skip, timeout: 40000 }, async () => {
  const { ctx, page, pid } = await game()
  try {
    const client = await ctx.browser()?.newBrowserCDPSession() ?? await ctx.newCDPSession(page)
    await client.send('Target.createTarget', { url: 'about:blank', newWindow: true })
    await until('blocked', () => foreground(pid, 0, signal))
  } finally {
    await ctx.close()
  }
})

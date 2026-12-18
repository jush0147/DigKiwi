// Interactive, offline Windows display check. Uses no website or signed-in profile.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { windowsSampler } from './native.mjs'
import { pixels } from './pixels.mjs'
import { palette } from './vision.mjs'
const ctx = await chromium.launchPersistentContext('', {
  channel: 'chrome',
  headless: false,
  viewport: null,
  offline: true,
  chromiumSandbox: true,
  args: ['--start-maximized', '--mute-audio'],
})
try {
  const page = ctx.pages()[0]
  await page.setContent(
    '<style>body{background:black;color:white}#stage{display:flex;align-items:flex-start;gap:10px;justify-content:center}</style><center>DigKiwi • OFFLINE CANVAS CHECK</center><div id="stage"><canvas id="holdCanvas" width=80 height=80></canvas><canvas id="myCanvas" width=200 height=400></canvas><canvas id="queueCanvas" width=80 height=300></canvas></div>',
  )
  await page.evaluate((palette) => {
    for (const c of document.querySelectorAll('canvas')) {
      const ctx = c.getContext('2d')
      for (let i = 0; i < c.height / 20; i++)
        for (let j = 0; j < c.width / 20; j++) {
          ctx.fillStyle = 'rgb(' + Object.values(palette)[(3 * i + j) % 8].join(',') + ')'
          ctx.fillRect(j * 20, i * 20, 19, 19)
        }
    }
  }, palette)
  await page.waitForTimeout(350)
  const direct = await page.evaluate(pixels)
  let relocated = 0
  const sample = await windowsSampler(page, undefined, () => relocated++)
  const times = []
  try {
    for (let n = 0; n < 24; n++) {
      const t = performance.now()
      const s = await sample()
      times.push(performance.now() - t)
      for (const name of ['board', 'hold', 'next'])
        assert.deepEqual(s[name], direct[name], name + ' centres')
    }
    await page.locator('#stage').evaluate((el) => {
      el.style.transform = 'translateY(12px)'
    })
    await page.waitForTimeout(150)
    const shifted = await sample()
    for (const name of ['board', 'hold', 'next']) assert.deepEqual(shifted[name], direct[name])
    assert.equal(relocated, 1)
    await page.locator('#queueCanvas').evaluate((el) => {
      el.style.transform = 'translateX(8px)'
    })
    await assert.rejects(sample(), /layout changed/)
    console.log('rigid translation verified, independent movement rejected')
    console.log(
      'canvas matches:',
      times.length,
      'P50/P95 ms',
      times.sort((a, b) => a - b)[12].toFixed(1),
      times[22].toFixed(1),
    )
  } finally {
    sample.close()
  }
} finally {
  await ctx.close()
}

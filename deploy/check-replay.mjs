// This command opens a completed, public 100L replay only. No game navigation or inputs.
import { dedicated, origin } from './browser.mjs'
import { pixels } from './pixels.mjs'
import { compositor } from './composite.mjs'
import { decode } from './vision.mjs'
import assert from 'node:assert/strict'
const id = process.argv[2] ?? '102244495'
assert(/^\d{1,15}$/.test(id))
const { context, page } = await dedicated()
try {
  await page.goto(origin + '/replay/' + id, { waitUntil: 'load' })
  const play = page.locator('#pause')
  await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
  await page.waitForTimeout(1200)
  if ((await play.isDisabled()) && (await page.locator('#load').isVisible()))
    await page.locator('#load').click()
  await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
  await page.waitForFunction(() => document.getElementById('pause')?.disabled === false, null, {
    timeout: 15000,
  })
  if ((await play.innerText()).trim() === 'Play') await play.click()
  await page.waitForTimeout(900)
  if ((await play.innerText()).trim() === 'Pause') await play.click()
  console.log('Player control:', await play.innerText())
  await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
  const screenshot = await compositor(page)
  const ms = []
  for (let i = 0; i < 12; i++) {
    if (i > 0 && i % 3 === 0) {
      await page.locator('#next').click()
      await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
      await page.waitForTimeout(150)
    }
    const direct = await page.evaluate(pixels)
    const t = performance.now()
    const presented = await screenshot()
    ms.push(performance.now() - t)
    const a = decode(direct, 100),
      b = decode(presented, 100)
    assert.deepEqual(b, a)
    assert(a.garbage_rows > 0)
  }
  console.log(
    'Matched 12 pairs of board, Hold and Next-5 in the official replay. Capture ms',
    ms.map(Math.round),
  )
} finally {
  await context.close()
}

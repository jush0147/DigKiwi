import { chromium } from 'playwright-core'
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { Desk } from './desk.mjs'
import { chromePid } from './native.mjs'
import { randomUUID } from 'node:crypto'

export async function launcher({ headless = false, services = {} } = {}) {
  const ctx = await chromium.launchPersistentContext('', {
    channel: 'chrome',
    chromiumSandbox: true,
    headless,
    offline: true,
    viewport: headless ? { width: 1100, height: 700 } : null,
    args: headless ? [] : ['--app=about:blank', '--window-size=1100,760', '--mute-audio'],
  })
  const page = ctx.pages()[0] ?? (await ctx.newPage())
  const token = randomUUID()
  let desk
  try {
    desk = new Desk({
      launcherPid: headless ? undefined : await chromePid(page),
      ...services,
      onUpdate: (e) => {
        if (!page.isClosed()) void page.evaluate((e) => window.receive(e), e).catch(() => desk.close())
      },
    })
  } catch (error) {
    await ctx.close()
    throw error
  }
  const close = () => {
    desk.close()
    void ctx.close().catch(() => {})
  }
  page.on('close', close)
  page.on('crash', close)
  ctx.on('close', () => desk.close())
  try {
    await page.goto('about:blank')
    await page.exposeBinding('desktop', async ({ page: p, frame }, key, action, data) => {
      if (key !== token || p !== page || frame !== page.mainFrame() || page.url() !== 'about:blank')
        throw Error('Invalid launcher context')
      return desk.dispatch(action, data)
    })
    const html = readFileSync(new URL('./launcher.html', import.meta.url), 'utf8')
    await page.setContent(html.replace('__BRIDGE_KEY__', token))
    page.on('framenavigated', (frame) => {
      if (frame === page.mainFrame()) close()
    })
    await page.waitForFunction(() => window.ready === true, null, { timeout: 15000 })
    return { ctx, page, desk, close }
  } catch (error) {
    close()
    throw error
  }
}
if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const app = await launcher()
  process.once('SIGINT', app.close)
  process.once('SIGTERM', app.close)
}

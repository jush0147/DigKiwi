import { chromium } from 'playwright-core'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { origin, validAccount } from './runtime.mjs'
export { origin }
export const account = readFileSync(new URL('./local/account.txt', import.meta.url), 'utf8').trim()
assert(validAccount(account), 'invalid local account')
export const url = origin + '/?play=3&mode=3'
export async function dedicated(signal) {
  assert(process.platform === 'win32' && process.env.LOCALAPPDATA)
  const context = await chromium.launchPersistentContext(
    join(process.env.LOCALAPPDATA, 'DigKiwi', 'Chrome'),
    {
      channel: 'chrome',
      headless: false,
      chromiumSandbox: true,
      viewport: null,
      args: ['--start-maximized', '--mute-audio'],
      timeout: 20000,
    },
  )
  try {
    signal?.throwIfAborted()
    signal?.addEventListener(
      'abort',
      () => {
        void context.close().catch(() => {})
      },
      { once: true },
    )
    const page = context.pages()[0] ?? (await context.newPage())
    assert(context.pages().length === 1, 'Close additional tabs in the dedicated profile')
    page.setDefaultTimeout(10000)
    await page.goto(origin + '/u/' + account, { waitUntil: 'domcontentloaded', timeout: 30000 })
    console.log(
      'Checking dedicated hidden account:',
      (await page.title()).replaceAll(account, '[profile]'),
    )
    await page.getByText('Hidden account', { exact: true }).waitFor({ timeout: 90000 })
    assert.equal(page.url(), origin + '/u/' + account)
    assert.equal((await page.locator('nav .umd-uname').textContent()).trim(), account, 'Wrong sign-in')
    assert.equal((await page.locator('h1').first().innerText()).trim(), account)
    return { context, page }
  } catch (e) {
    await context.close()
    throw e
  }
}

export async function standby(page) {
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page
    .locator('#ch1 a[href="/u/' + account + '"]')
    .first()
    .waitFor({ timeout: 35000 })
    .catch(async (e) => {
      console.error(
        'Waiting room:',
        await page.title(),
        await page
          .locator('#stage')
          .innerText()
          .catch(() => ''),
      )
      throw e
    })
  await page.locator('#lrem').getByText('100', { exact: true }).waitFor()
  assert.equal(page.url(), url)
  assert((await page.locator('#ch1').innerText()).includes('You are signed in as ' + account + '.'))
  assert.match(await page.locator('#ch1').innerText(), /your private room/)
  await page.locator('#myCanvas').evaluate((el) => el.scrollIntoView({ block: 'center' }))
  assert(await page.evaluate(() => document.hasFocus() && !document.hidden), 'game tab not focused')
}

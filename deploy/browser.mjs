import { openProfile, visibleStatus } from './profile.mjs'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { origin, validAccount } from './runtime.mjs'
export { origin }
export const account = readFileSync(new URL('./local/account.txt', import.meta.url), 'utf8').trim()
assert(validAccount(account), 'invalid local account')
export const url = origin + '/?play=3&mode=3'
export function dedicated(signal, notify) {
  return openProfile(account, signal, notify)
}

export async function standby(page, reload = false) {
  if (reload) assert.equal(page.url(), url, 'wrong reload target')
  const opts = { waitUntil: 'domcontentloaded', timeout: 30000 }
  const response = reload ? await page.reload(opts) : await page.goto(url, opts)
  if (
    !response ||
    !response.ok() ||
    page.url() !== url ||
    (await page.evaluate(visibleStatus, {})) === 'challenge'
  )
    throw Error('進入模式時遭遇網站驗證或存取限制。此局已記帳，未送鍵。請勿重開，請向站方確認。')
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

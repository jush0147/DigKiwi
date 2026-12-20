import { openProfile, visibleStatus } from './profile.mjs'
import assert from 'node:assert/strict'
import { setTimeout as sleep } from 'node:timers/promises'
import { readFileSync } from 'node:fs'
import { origin, validAccount } from './runtime.mjs'
export { origin }
export const account = readFileSync(new URL('./local/account.txt', import.meta.url), 'utf8').trim()
assert(validAccount(account), 'invalid local account')
export const url = origin + '/?play=3&mode=3'
export function dedicated(signal, notify) {
  return openProfile(account, signal, notify)
}

export async function standby(page, reload = false, signal, onDocument) {
  signal?.throwIfAborted()
  if (reload) assert.equal(page.url(), url, 'wrong reload target')
  const opts = { waitUntil: 'domcontentloaded', timeout: 30000 }
  const response = reload ? await page.reload(opts) : await page.goto(url, opts)
  signal?.throwIfAborted()
  if (
    !response ||
    !response.ok() ||
    page.url() !== url ||
    (await page.evaluate(visibleStatus, {})) === 'challenge'
  )
    throw Error('進入模式時遭遇網站驗證或存取限制。此局已記帳，未送鍵。請勿重開，請向站方確認。')
  signal?.throwIfAborted()
  await onDocument?.()
  // A stopped challenge must never leave a delayed scroll or game input.
  const until = performance.now() + 35000
  while (true) {
    signal?.throwIfAborted()
    assert.equal(page.url(), url)
    if (
      (await page
        .locator('#ch1 a[href="/u/' + account + '"]')
        .first()
        .isVisible()) &&
      (await page.locator('#lrem').getByText('100', { exact: true }).isVisible())
    )
      break
    if (performance.now() >= until) throw Error('私人房或開場尚未確認，已停止。')
    await sleep(80, undefined, { signal })
  }
  signal?.throwIfAborted()
  assert.equal(page.url(), url)
  assert((await page.locator('#ch1').innerText()).includes('You are signed in as ' + account + '.'))
  assert.match(await page.locator('#ch1').innerText(), /your private room/)
  signal?.throwIfAborted()
  await page.evaluate(() => document.querySelector('#myCanvas').scrollIntoView({ block: 'center' }))
  assert(await page.evaluate(() => document.hasFocus() && !document.hidden), 'game tab not focused')
}

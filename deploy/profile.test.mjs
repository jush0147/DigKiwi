// A disposable offline browser. All documents are synthetic, with no dedicated profile.
import test from 'node:test'
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { checkProfile, profileUrl } from './profile.mjs'

test('profile URL only accepts the dedicated account alphabet, no redirects or game options', () => {
  assert.equal(profileUrl('offline-1'), 'https://jstris.jezevec10.com/u/offline-1')
  for (const name of ['', '../', '?play=3', 'offline/a', 'https://example.com', 'a'.repeat(33)])
    assert.throws(() => profileUrl(name))
})
test('offline Chrome identifies the hidden account, rejects challenges and never refreshes', async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true, chromiumSandbox: true })
  try {
    const page = await browser.newPage({ offline: true })
    const name = 'offline'
    const expected = profileUrl(name)
    const good = '<nav><span class="umd-uname">offline</span></nav><h1>offline</h1><p>Hidden account</p>'
    const notices = [],
      documents = []
    let body = good,
      status = 200
    await page.route('**/*', (route) => {
      const req = route.request()
      if (!req.isNavigationRequest()) return route.abort()
      documents.push(req.url())
      return route.fulfill({ status, body, contentType: 'text/html; charset=utf-8' })
    })
    const check = (timeout = 0) =>
      checkProfile(page, name, undefined, (e) => notices.push(e.status), timeout)
    await check()
    assert.equal(await page.evaluate(() => navigator.onLine), false)
    for (const [html, code, reason] of [
      [good.replace('offline', 'other'), 200, /不符/],
      [good.replace('<h1>offline', '<h1>other'), 200, /不符/],
      [good.replace('<p>', '<p hidden>'), 200, /Hidden account/],
      [good.replace('Hidden account', 'Not Hidden account'), 200, /Hidden account/],
      ['<a href="/login">Login</a>', 200, /未登入/],
      ['<title>Just a moment…</title>' + good, 403, /Cloudflare/],
      ['<title>請稍候…</title>', 200, /Cloudflare/],
      [good, 429, /限制請求/],
      [good, 403, /拒絕/],
      ['<script>history.replaceState(null,"","/u/other")</script>' + good, 200, /網址不符/],
    ]) {
      const count = documents.length
      body = html
      status = code
      await assert.rejects(check(code === 403 && html.includes('moment') ? 350 : 0), reason)
      assert.equal(documents.length, count + 1)
    }
    assert.deepEqual(notices, ['challenge', 'challenge'])
    assert(documents.every((url) => url === expected))
  } finally {
    await browser.close()
  }
})

test('a transient challenge may clear on its own, never by taking an action or navigating again', async () => {
  let visits = 0,
    reads = 0
  const notices = []
  const page = {
    goto: async (target) => {
      assert.equal(target, profileUrl('offline'))
      visits++
      return { status: () => 403 }
    },
    evaluate: async () => (++reads === 1 ? 'challenge' : 'profile'),
    getByText: () => ({ isVisible: async () => true }),
    url: () => profileUrl('offline'),
  }
  await checkProfile(page, 'offline', undefined, (e) => notices.push(e.status))
  const cancelled = AbortSignal.abort()
  await assert.rejects(checkProfile(page, 'offline', cancelled), /aborted/)
  assert.equal(visits, 1)
  assert.deepEqual(notices, ['challenge'])
})

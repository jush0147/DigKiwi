// Account preflight only. No game URL, input handler, decision process or start reservation.
import assert from 'node:assert/strict'
import { join } from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { chromium } from 'playwright-core'
import { origin, validAccount } from './runtime.mjs'

export function profileUrl(name) {
  assert(validAccount(name), '請先設定專用帳號。')
  return origin + '/u/' + name
}

// This runs on the page. Return only a status, never account text, page contents or tokens.
export function visibleStatus({ expected, name }) {
  const visible = (element) =>
    !!element && element.checkVisibility() && element.getClientRects().length > 0
  if (
    /just a moment|請稍候|请稍候|稍等片刻|attention required.*cloudflare|security verification.*cloudflare/i.test(
      document.title,
    ) ||
    [...document.querySelectorAll('iframe[src^="https://challenges.cloudflare.com/"]')].some(visible)
  )
    return 'challenge'
  if (!name) return 'waiting'
  if (location.origin !== new URL(expected).origin) return 'redirect'
  if (location.pathname === '/login') return 'login'
  if (location.href !== expected) return 'redirect'
  const users = document.querySelectorAll('nav .umd-uname')
  const user = users[0],
    heading = document.querySelector('h1')
  if (users.length > 1 || (user && user.textContent.trim() !== name)) return 'mismatch'
  if (!user && [...document.querySelectorAll('a[href="/login"]')].some(visible)) return 'login'
  if (!user || !visible(heading)) return 'waiting'
  if (heading.innerText.trim() !== name) return 'mismatch'
  return 'profile'
}

const reasons = {
  challenge:
    'Cloudflare 驗證未通過。請按「人工驗證」，完成後關閉專用 Chrome，再按「只檢查帳號」。若仍循環，請停止重試並聯絡站方。',
  login: '未登入。請按「專用登入」登入授權帳號，關閉視窗後再檢查。',
  mismatch: '登入名稱或帳號頁與設定不符。請核對專用帳號，勿使用個人帳號。',
  redirect: '帳號頁網址不符。請用「人工驗證」確認網站狀態。',
  profile: '無法確認 Hidden account。請用「人工驗證」核對隱藏狀態與英文介面。',
  waiting: '未能辨識帳號頁。請按「人工驗證」檢查登入與網路狀態。',
  blocked: '站方拒絕存取或限制請求。請停止重試並向站方確認。',
}
export async function checkProfile(page, name, signal, notify = () => {}, timeout = 12000) {
  signal?.throwIfAborted()
  const expected = profileUrl(name)
  const response = await page.goto(expected, { waitUntil: 'domcontentloaded', timeout: 30000 })
  const code = response?.status()
  if (code === 429) throw Error(reasons.blocked)
  const deadline = performance.now() + timeout
  let challenged = false
  while (true) {
    signal?.throwIfAborted()
    let status
    try {
      status = await page.evaluate(visibleStatus, { expected, name })
      if (code >= 400 && !challenged && status !== 'challenge') throw Error(reasons.blocked)
      if (
        status === 'profile' &&
        (await page.getByText('Hidden account', { exact: true }).isVisible())
      ) {
        if (page.url() !== expected) throw Error(reasons.redirect)
        signal?.throwIfAborted()
        return
      }
    } catch (e) {
      if (!/execution context was destroyed/i.test(e.message)) throw e
      status = 'waiting'
    }
    if (status === 'challenge' && !challenged) {
      challenged = true
      notify({ status, reason: '偵測到 Cloudflare，等待網站自行完成驗證。請勿連續重試。' })
    }
    if (!['waiting', 'profile', 'challenge'].includes(status))
      throw Error(reasons[status] || reasons.waiting)
    if (performance.now() >= deadline)
      throw Error(challenged && status === 'waiting' ? reasons.challenge : reasons[status])
    // Check the already open document only. Never reload or interact with a challenge.
    await sleep(250, undefined, { signal })
  }
}

export async function openProfile(name, signal, notify) {
  profileUrl(name)
  signal?.throwIfAborted()
  assert(process.platform === 'win32' && process.env.LOCALAPPDATA)
  const context = await chromium
    .launchPersistentContext(join(process.env.LOCALAPPDATA, 'DigKiwi', 'Chrome'), {
      channel: 'chrome',
      headless: false,
      chromiumSandbox: true,
      viewport: null,
      args: ['--start-maximized', '--mute-audio'],
      timeout: 20000,
    })
    .catch((e) => {
      if (
        /ProcessSingleton|profile.*in use|Target page, context or browser has been closed|existing browser session/i.test(
          e.message,
        )
      )
        throw Error('無法開啟專用 Chrome。請先關閉登入、驗證與回放視窗，再檢查帳號。')
      throw e
    })
  const cancelOpening = () => void context.close().catch(() => {})
  try {
    signal?.throwIfAborted()
    signal?.addEventListener('abort', cancelOpening, { once: true })
    const page = context.pages()[0] ?? (await context.newPage())
    const single = () => assert(context.pages().length === 1, '請關閉專用 Chrome 的其他分頁。')
    single()
    page.setDefaultTimeout(10000)
    await checkProfile(page, name, signal, notify)
    single()
    return { context, page }
  } catch (e) {
    await context.close().catch(() => {})
    signal?.throwIfAborted()
    if (e.name === 'TimeoutError' || /net::ERR_/i.test(e.message))
      throw Error('帳號頁連線失敗。請用「人工驗證」確認網站及網路狀態。')
    if (/Target page, context or browser has been closed/i.test(e.message))
      throw Error('專用視窗已關閉，未完成帳號檢查。')
    throw e
  } finally {
    // The verified window is now owned by the launcher, not this batch.
    signal?.removeEventListener('abort', cancelOpening)
  }
}

export async function checkOnly(name, signal, notify) {
  const { context } = await openProfile(name, signal, notify)
  await context.close()
  signal.throwIfAborted()
  return true
}

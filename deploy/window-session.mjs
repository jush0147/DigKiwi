// One dedicated game window belongs to the launcher, across challenge batches.
// No controller, AbortSignal, engine, counters or board state survive a stop.
import assert from 'node:assert/strict'
import { ReplayTracker } from './result.mjs'

export class GameWindow {
  replays = new ReplayTracker()
  #previous = { status: 'operation' }
  get previous() {
    return this.#previous
  }
  set previous(result) {
    // End-card recognition only. Discard all game counters and board data.
    this.#previous =
      result.status === 'finish' && result.remaining === 0
        ? { status: 'finish', remaining: 0, elapsed_ms: result.elapsed_ms }
        : { status: ['bound', 'topout'].includes(result.status) ? result.status : 'operation' }
  }
  unsafe = false
  #opened
  #account
  constructor(onClosed = () => {}) {
    this.onClosed = onClosed
  }
  get reusable() {
    return !!this.#opened && !this.#opened.page.isClosed()
  }
  async acquire(browser, signal, notify) {
    signal.throwIfAborted()
    if (this.reusable) {
      const { context, page } = this.#opened
      assert(!this.unsafe, '請關閉未能安全釋放按鍵的專用視窗。')
      assert(
        this.#account === browser.account && page.url() === browser.url,
        '專用帳號或遊戲頁已變更，未送鍵。',
      )
      assert(
        context.pages().length === 1 && context.pages()[0] === page,
        '請先關閉專用 Chrome 的其他分頁。',
      )
      // Only an explicit new Start may activate this tab. Never recover focus in a running batch.
      await page.bringToFront()
      signal.throwIfAborted()
      return { context, page, reused: true }
    }
    if (this.#opened) {
      assert(!this.#opened.context.pages().length, '專用遊戲頁已關閉，請先關閉其他專用分頁。')
      await this.close()
    }
    signal.throwIfAborted()
    const opened = (this.#opened = await browser.dedicated(signal, notify))
    opened.context.once('close', () => {
      if (this.#opened !== opened) return
      this.#opened = undefined
      this.#account = undefined
      this.replays = new ReplayTracker()
      this.onClosed()
    })
    this.#account = browser.account
    this.unsafe = false
    this.previous = { status: 'operation' }
    return { ...this.#opened, reused: false }
  }
  async close() {
    const prior = this.#opened
    this.#opened = undefined
    this.#account = undefined
    this.replays = new ReplayTracker()
    await prior?.context.close().catch(() => {})
  }
}

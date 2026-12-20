// Pure UI classification. None of these strings or timings enter the engine.
import assert from 'node:assert/strict'

export const victory = (s) =>
  typeof s === 'string' &&
  /^(?:finish(?:ed)?|complete(?:d)?|success|congratulations)[!.]*$/i.test(s.trim())
export const topout = (s) =>
  typeof s === 'string' && /^(game over|top out|topped out)[!.]*$/i.test(s.trim())
export const countdown = (s) => /^(?:READY|GO)!?$/i.test(s)
const clock = /^(?:(\d{1,3}):)?([0-5]?\d\.\d{3})$/
const detail =
  /^Your previous record was (?:\d{1,3}:)?[0-5]?\d\.\d{3} achieved \d+ days? ago\. The improvement is (?:\d{1,3}:)?[0-5]?\d\.\d{3}\.$/i
const first = 'This was your first game. Get another PB to track the improvement.'
const title = /^YOUR NEW PERSONAL BEST[!.]*$/i
const byline = /^Cheese race 100L by \[profile\]$/i
const lines = (s) =>
  s
    .split(/\r?\n/)
    .map((x) => x.trim().replace(/\s+/g, ' '))
    .filter(Boolean)
const pbDetail = (s) => detail.test(s) || s === first

// Tie a visible clock to the completed attempt. A time or a PB title by
// itself can never establish a finish, authorize moves or change a score.
export function resultTime(stage, elapsed) {
  if (typeof stage !== 'string' || !(elapsed > 0)) return null
  const [head, ...rest] = lines(stage)
  const match = clock.exec(head)
  if (!match || !rest.every((x) => victory(x) || title.test(x) || pbDetail(x) || byline.test(x)))
    return null
  const ms = Math.round((Number(match[1] || 0) * 60 + Number(match[2])) * 1000)
  return ms > 0 && Math.abs(ms - elapsed) < 2000 ? { text: head, ms } : null
}
export function personalBest(text) {
  if (typeof text !== 'string') return false
  const parts = lines(text)
  return (
    parts.some((s) => title.test(s)) &&
    parts.every((s) => title.test(s) || pbDetail(s) || byline.test(s) || clock.test(s) || victory(s))
  )
}

export class RestartTransition {
  constructor(previous) {
    assert(['bound', 'finish', 'topout', 'operation'].includes(previous?.status), 'no restart outcome')
    this.previous = previous
    this.sent = false
    this.sawCountdown = false
  }
  dispatched() {
    assert(!this.sent && this.armed, 'duplicate or unarmed restart')
    this.sent = true
  }
  canReload(view) {
    if (!this.sent || view.captions.some((x) => lines(x).some(countdown))) return false
    if (!view.captions.length)
      return Number.isInteger(view.remaining) && view.remaining >= 0 && view.remaining <= 100
    // Permit the exact previous end card only if F4 never produced a countdown.
    return (
      !this.sawCountdown &&
      this.last === JSON.stringify(view) &&
      ['finish', 'topout'].includes(this.previous.status)
    )
  }
  observe(view, now) {
    const { captions, remaining } = view
    const parts = captions.flatMap(lines)
    const afterFinish = this.previous.status === 'finish' && this.previous.remaining === 0
    const afterLoss = ['topout', 'operation', 'bound'].includes(this.previous.status)
    const hasPB = parts.some((x) => title.test(x))
    const hasCountdown = parts.some(countdown)
    // Never discard a second unknown caption behind a recognized one.
    for (const text of parts) {
      if (this.sent && countdown(text)) continue
      if (afterLoss && topout(text)) continue
      if (
        afterFinish &&
        (victory(text) ||
          title.test(text) ||
          (hasPB && pbDetail(text)) ||
          (byline.test(text) && (hasPB || parts.some((x) => clock.test(x)))) ||
          (clock.test(text) && resultTime(text, this.previous.elapsed_ms)))
      )
        continue
      throw Error(this.sent ? 'unexpected overlay after restart' : 'unexpected overlay before restart')
    }
    if (this.sent) {
      if (hasCountdown) this.sawCountdown = true
      if (parts.length) return hasCountdown ? 'countdown' : 'clearing'
      return this.sawCountdown && remaining === 100 ? 'opening' : 'await_countdown'
    }
    if (afterFinish) assert([null, 0].includes(remaining), 'unexpected live counter before restart')
    // Let transient result banners fade. Persistent, verified end cards
    // may require F4 to dismiss. Wait for a stable card before arming it.
    const tag = JSON.stringify(view)
    if (this.last !== tag) {
      this.last = tag
      this.since = now
    }
    this.armed = !parts.length || now - this.since >= 500
    return this.armed ? 'ready' : 'settling'
  }
}

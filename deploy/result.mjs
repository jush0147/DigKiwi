import { replayUrl } from './runtime.mjs'

// A potentially stale Replay link is never evidence for another attempt.
// Retain IDs for the lifetime of the tab, including links seen before play.
export class ReplayTracker {
  #seen = new Set()
  #id(url) {
    return replayUrl(url)?.replace(/\/$/, '')
  }
  remember(links) {
    for (const url of links) if (this.#id(url)) this.#seen.add(this.#id(url))
  }
  take(links) {
    const fresh = new Map()
    for (const url of links) {
      const id = this.#id(url)
      if (id && !this.#seen.has(id)) fresh.set(id, url)
    }
    this.remember(links)
    if (fresh.size > 1) throw Error('ambiguous official Replay links')
    return fresh.values().next().value
  }
}

// Only the verified grey terminal branch in race() can produce a candidate.
export function reconcile(result, freshLink) {
  if (
    result.status !== 'awaiting_replay' ||
    !replayUrl(freshLink) ||
    !Number.isSafeInteger(result.candidate) ||
    result.candidate < 100
  )
    return result
  return {
    ...result,
    status: 'finish',
    remaining: 0,
    locked: result.candidate,
    confirmedBy: 'terminal_board_and_new_replay',
  }
}

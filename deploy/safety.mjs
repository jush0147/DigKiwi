import assert from 'node:assert/strict'
import {
  closeSync,
  openSync,
  writeFileSync,
  readFileSync,
  mkdirSync,
  existsSync,
  unlinkSync,
  renameSync,
} from 'node:fs'
import { join } from 'node:path'

export class Pace {
  constructor(pps, now) {
    assert(Number.isFinite(pps) && pps >= 0.25 && pps <= 4, 'PPS must be 0.25 to 4')
    this.interval = 1000 / pps
    this.confirm(now)
  }
  confirm(now) {
    this.due = now + this.interval
  }
  wait(now) {
    return Math.max(0, this.due - now)
  }
  check(now) {
    assert(this.wait(now) === 0, 'rate limit')
  }
}
export function reserve(dir, now = Date.now(), options = {}) {
  mkdirSync(dir, { recursive: true })
  const lock = join(dir, 'session.lock'),
    file = join(dir, 'starts.json')
  const fd = openSync(lock, 'wx')
  closeSync(fd)
  const release = () => unlinkSync(lock)
  try {
    const state = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : { starts: [], end: 0 }
    assert(
      Array.isArray(state.starts) &&
        state.starts.every((t) => Number.isSafeInteger(t) && t > 0 && t <= now),
    )
    assert(
      Number.isSafeInteger(state.end) && state.end >= 0 && state.end <= now,
      'clock or ledger error',
    )
    const recent = state.starts.filter((t) => now - t < 86400000)
    // Only the separately approved third engineering entry may use the
    // shorter cooldown. Ordinary starts retain the ten minute lower bound.
    const debugFile = join(dir, 'one-debug.json')
    const debug = recent.length === 2 && existsSync(debugFile)
    assert(!state.end || now - state.end >= (debug ? 60000 : 600000), 'cooldown after stop')
    if (recent.length) {
      // A separately documented one-shot grant must reference the preceding
      // stopped session. It cannot be reused, survive the window or waive cooldown.
      const grantFile = debug ? debugFile : join(dir, 'one-extra.json')
      assert((recent.length === 1 || debug) && existsSync(grantFile), 'one start per rolling 24 hours')
      const grant = JSON.parse(readFileSync(grantFile, 'utf8'))
      const previous = recent.at(-1)
      if (debug) {
        assert.deepEqual(grant.previousStarts, recent, 'wrong previous starts')
        assert(
          options.strategy === 'flux' && options.pps === 2 && options.bound === null,
          'wrong debug configuration',
        )
        assert(grant.expires <= state.end + 7200000, 'debug grant window')
      }
      assert(
        grant.previousStart === previous &&
          grant.previousEnd === state.end &&
          grant.limit === 1 &&
          state.end > 0 &&
          grant.previousEnd >= grant.previousStart &&
          Number.isSafeInteger(grant.expires) &&
          grant.expires > now &&
          grant.expires <= previous + 86400000,
        'invalid or stale start approval',
      )
      renameSync(grantFile, join(dir, 'consumed-' + previous + '.json'))
    }
    function save() {
      writeFileSync(file + '.new', JSON.stringify(state), { flag: 'wx', flush: true })
      renameSync(file + '.new', file)
    }
    state.starts.push(now)
    save() // debit before dispatch, including failed starts
    let done = false
    return (end = Date.now()) => {
      assert(!done && end >= now)
      done = true
      state.end = end
      save()
      release()
    }
  } catch (e) {
    release()
    throw e
  }
}

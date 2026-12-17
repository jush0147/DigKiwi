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
    if (options.engineering === true) {
      assert(!state.engineeringComplete, 'engineering acceptance already completed')
      assert(
        options.strategy === 'flux' && options.pps === 2 && options.bound === null,
        'wrong engineering configuration',
      )
    } else {
      assert(!state.end || now - state.end >= 600000, 'cooldown after stop')
      assert(recent.length === 0, 'one start per rolling 24 hours')
    }
    function save() {
      writeFileSync(file + '.new', JSON.stringify(state), { flag: 'wx', flush: true })
      renameSync(file + '.new', file)
    }
    state.starts.push(now)
    save() // debit before dispatch, including failed starts
    let done = false
    return (end = Date.now(), finished = false) => {
      assert(!done && end >= now)
      done = true
      state.end = end
      if (options.engineering && finished) state.engineeringComplete = true
      save()
      release()
    }
  } catch (e) {
    release()
    throw e
  }
}

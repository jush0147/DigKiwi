import assert from 'node:assert/strict'

// One series can produce at most one completed submission. No retry on an error.
export function seriesOptions(attempts = 1, bound = null) {
  assert(attempts === 'goal' || (Number.isSafeInteger(attempts) && attempts >= 1), '無效的嘗試次數。')
  if (attempts !== 1)
    assert(Number.isInteger(bound) && bound >= 100 && bound <= 65535, '連跑需要設定有效的 100L Bound。')
  return attempts
}
export function shouldRestart({ attempts, bound, index, result }) {
  seriesOptions(attempts, bound)
  assert(Number.isSafeInteger(index) && index >= 1)
  if (attempts !== 'goal' && index >= attempts) return false
  if (result?.status !== 'bound') return false
  const { locked, remaining, upper } = result
  // Require actual progress through at least the opening nine garbage lines.
  // This prevents an impossible target from causing immediate restart loops.
  return (
    Number.isSafeInteger(locked) &&
    locked >= 100 - remaining &&
    locked <= bound &&
    Number.isInteger(remaining) &&
    remaining > 0 &&
    remaining <= 91 &&
    Number.isInteger(upper) &&
    upper >= 0 &&
    upper < remaining
  )
}

export async function runSeries({ attempts = 1, bound = null, signal, play }) {
  seriesOptions(attempts, bound)
  for (let index = 1; ; index++) {
    signal.throwIfAborted()
    const result = await play(index)
    signal.throwIfAborted()
    if (!shouldRestart({ attempts, bound, index, result })) return result
  }
}

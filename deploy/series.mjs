import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { setTimeout as sleep } from 'node:timers/promises'

export function seriesOptions(attempts = 1, bound = null) {
  assert(
    attempts === 'goal' || attempts === 'time' || (Number.isSafeInteger(attempts) && attempts > 0),
    '無效的嘗試次數。',
  )
  if (bound !== null) assert(Number.isInteger(bound) && bound >= 1 && bound <= 65535, '無效的 Bound。')
  return attempts
}
export function policy(input) {
  const {
    bound = null,
    minutes = null,
    target = null,
    rate = 6,
    finishRate = 6,
    reloadOnce = false,
    giveUp = false,
  } = input
  const attempts = seriesOptions(input.attempts, bound)
  assert(typeof reloadOnce === 'boolean' && (!reloadOnce || attempts !== 1), '單局不允許重整。')
  assert(
    typeof giveUp === 'boolean' && (!giveUp || (attempts !== 1 && Object.hasOwn(pace.rows, String(bound)))),
    '提早放棄只用於連跑，Bound 需在 156 至 180 顆。',
  )
  assert(
    attempts === 'time'
      ? Number.isFinite(minutes) && minutes > 0 && Number.isSafeInteger(Math.ceil(minutes * 60000))
      : minutes === null,
    '請設定運行分鐘數。',
  )
  assert(
    target === null || (Number.isInteger(target) && target >= 100 && target <= 65535),
    '請設定達標顆數。',
  )
  assert(Number.isInteger(rate) && rate >= 1 && rate <= 12, '重開頻率應為每分鐘 1 至 12 局。')
  assert(
    Number.isInteger(finishRate) && finishRate >= 1 && finishRate <= 12,
    '完賽頻率應為每小時 1 至 12 局。',
  )
  return { attempts, bound, minutes, target, rate, finishRate, reloadOnce, giveUp }
}
// Optional, off by default: fewest rows to have dug after 28, 35, .. locks for a restart not to pay more.
// Fitted for one strategy (research/give_up). Unlike Bound, this gives up some games that would have made it.
const pace = JSON.parse(readFileSync(new URL('give-up.json', import.meta.url), 'utf8'))
export const givesUp = (strategy, bound) => strategy === pace.strategy && Object.hasOwn(pace.rows, String(bound))
export function tooSlow(bound, { locked, remaining }) {
  const rows = pace.rows[bound]?.[(locked - pace.first) / pace.every]
  return rows !== undefined && 100 - remaining < rows ? rows : null
}
// Both stop paths must certify upper < remaining. For Combo the original
// supply upper is separate, and must agree with the target and the slack gate.
export function validBoundStop(bound, { locked, remaining }, { upper, combo }) {
  return (
    Number.isInteger(bound) && bound >= 1 && bound <= 65535 &&
    Number.isInteger(locked) && locked >= 100 - remaining && locked <= bound &&
    Number.isInteger(remaining) && remaining > 0 && remaining <= 100 &&
    Number.isInteger(upper) && upper >= 0 && upper < remaining &&
    (combo === undefined ||
      (combo?.target === bound &&
        upper === remaining - 1 &&
        Number.isInteger(combo.supply_upper) &&
        combo.supply_upper >= remaining &&
        combo.supply_upper <= Math.min(remaining + 2, bound - locked)))
  )
}

export function shouldRestart(input) {
  const { attempts, bound, target, giveUp } = policy(input)
  const { index, result } = input
  assert(Number.isSafeInteger(index) && index > 0)
  if (typeof attempts === 'number' && index >= attempts) return false
  if (result?.status === 'finish')
    return (
      result.remaining === 0 &&
      Number.isSafeInteger(result.locked) &&
      result.locked >= 100 &&
      (target === null || result.locked > target)
    )
  if (result?.status === 'topout' || result?.status === 'operation') return true
  if (result?.status !== 'bound' || bound === null) return false
  if (result.slow !== undefined) return giveUp && tooSlow(bound, result) === result.slow
  return validBoundStop(bound, result, result)
}

// A timed run finishes the current attempt, never enters another after the deadline.
// Limits are applied to actual entries. A long attempt earns no burst credit.
export async function runSeries(input) {
  const opts = policy(input)
  const {
    signal,
    play,
    now = () => performance.now(),
    wait = sleep,
    notify = () => {},
    guard = async () => {},
  } = input
  const start = now(),
    until = opts.minutes === null ? Infinity : start + opts.minutes * 60000
  let faults = 0,
    previous,
    entered = start
  const completed = [...(input.recentFinishes ?? [])].sort((a, b) => a - b)
  let last,
    method = input.resume ? 'F4' : 'navigate',
    usedReload = false
  for (let index = 1; ; index++) {
    signal.throwIfAborted()
    if (index > 1) {
      const next = Math.max(
        entered + 60000 / opts.rate,
        completed.length >= opts.finishRate ? completed.at(-opts.finishRate) + 3600000 : 0,
      )
      if (next >= until || now() >= until) return last
      if (next > now()) notify({ status: 'waiting', delay: Math.ceil(next - now()) })
      while (next > now()) {
        signal.throwIfAborted()
        await wait(Math.min(1000, Math.ceil(next - now())), undefined, { signal })
        await guard()
      }
      if (now() >= until) return last
    }
    signal.throwIfAborted()
    entered = now()
    const result = await play(
      index,
      () => {
        entered = now()
      },
      method,
      () => now() < until,
    )
    signal.throwIfAborted()
    last = result
    if (result.status === 'finish') completed.push(now())
    if (!shouldRestart({ ...opts, index, result })) return result
    if (result.recovery === 'reload') {
      if (result.status !== 'operation' || method !== 'F4' || usedReload || !opts.reloadOnce) {
        notify({ status: 'faults', reason: 'F4 後未能同步，未啟用重整或本批已用過一次。' })
        return result
      }
      usedReload = true
      method = 'reload'
    } else method = 'F4'
    if (result.status === 'operation') {
      faults++
      if (faults >= 3 || previous === result.reason) {
        notify({ status: 'faults', reason: '相同操作異常連續出現，或已連續三局異常。請檢查日誌。' })
        return result
      }
      previous = result.reason
    } else {
      faults = 0
      previous = undefined
    }
  }
}

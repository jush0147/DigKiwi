import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'
import { move, drop, fall } from './physics.mjs'
import { track } from './vision.mjs'

// Unknown faults, focus/guard failures, site overlays, untrusted input,
// navigation, ledger, renderer and engine failures never authorize F4.
export function faultKind(error) {
  const message = String(error?.message ?? '').split('\n')[0]
  if (/^topout$/.test(message)) return 'topout'
  if (
    /^(?:unsupported pixel |unknown opacity |invalid preview |incomplete ghost|ghost mismatch|invalid garbage colour|floating garbage|changed while sampling|unstable capture|unexpected active piece or settled cells|no visual acknowledgement for |late visual acknowledgement|tap too close to DAS|soft drop (?:timeout|drift)|unverified soft drop time|blocked (?:shift|rotation)|landing mismatch|ground contact timeout|lock delay budget exhausted|no safe route|unconfirmed position|counter changed during piece|garbage changed during piece|Hold mismatch|preview shift mismatch|post-lock (?:Hold|queue)|line counter|garbage count|no visible garbage|no current piece|obstructed spawn|would cross deadline|unobservable lock|Bound (?:Hold|counter|queue|garbage) changed)/.test(
      message,
    )
  )
    return 'operation'
  return 'fatal'
}
export function transient(e) {
  return /^(unsupported pixel |unknown opacity |invalid preview |incomplete ghost|ghost mismatch|invalid garbage colour|floating garbage|unstable capture)/.test(
    e?.message,
  )
}
export function recoverableKey(e) {
  return (
    transient(e) ||
    /^(late visual acknowledgement|no visual acknowledgement for |unexpected active piece or settled cells|soft drop timeout|tap too close to DAS)/.test(
      e?.message,
    )
  )
}
// Conservative hypotheses: delivered key, missed key, gravity or one extra
// horizontal repeat. The board, Hold and all known previews must still agree.
export function locate(frame, o, queue, pose, target, key, others = []) {
  assert(
    frame.remaining === o.remaining &&
      frame.garbage_rows === o.garbage_rows &&
      frame.hold === queue.hold &&
      isDeepStrictEqual(frame.next, queue.queue),
    'unconfirmed position',
  )
  const candidates = [target, pose, ...others]
  if (key === 'Left' || key === 'Right') {
    try {
      candidates.push(move(o, target, key))
    } catch {}
  }
  const matches = new Map()
  for (const p of candidates) {
    try {
      const hit = track(frame, o.rows, p)
      matches.set(JSON.stringify(hit), hit)
    } catch {}
  }
  assert(matches.size === 1, 'unconfirmed position')
  return [...matches.values()][0]
}
// Where a piece may be if some moves of a burst did not arrive.
export function partial(o, start, list) {
  let poses = [start]
  for (const key of list) {
    const more = poses.flatMap((p) => {
      try {
        return [move(o, p, key)]
      } catch {
        return []
      }
    })
    poses = [...new Map([...poses, ...more].map((p) => [[p.x, p.y, p.r].join(','), p])).values()]
  }
  return poses
}
export async function observeTwice(io, o, q, pose, target, key, deadline, others) {
  await io.guard()
  const first = locate(await io.read(), o, q, pose, target, key, others)
  await io.sleep(12)
  await io.guard()
  const frame = await io.read()
  const second = locate(frame, o, q, pose, target, key, others)
  assert(
    isDeepStrictEqual(first, second) || isDeepStrictEqual(fall(o.rows, first), second),
    'unconfirmed position',
  )
  assert(io.now() < deadline, 'ground contact timeout')
  return { frame, actual: second }
}
// Repair only the route. Target orientation and exact four-cell placement
// stay frozen. No Hold, no draws, no strategy re-query, no speculative inputs.
export function reroute(o, start, landing) {
  assert(start.piece === landing.piece, 'no safe route')
  const paths = [[start, []]],
    visited = new Set()
  for (let i = 0; i < paths.length && i < 1800; i++) {
    const [p, path] = paths[i]
    const k = [p.x, p.y, p.r].join(',')
    if (visited.has(k)) continue
    visited.add(k)
    if (isDeepStrictEqual(drop(o.rows, p), landing)) return [...path, 'HD']
    if (path.length >= 12) continue
    for (const key of ['Left', 'Right', 'CW', 'CCW', 'Rot180', 'SD']) {
      try {
        const next = move(o, p, key)
        if (next.y <= 20 && !visited.has([next.x, next.y, next.r].join(',')))
          paths.push([next, [...path, key]])
      } catch {}
    }
  }
  throw Error('no safe route')
}

// Offline postprocessor. No timer, seed, simulator, network or future frame as input.
import { cells, drop, fall, move, plan, spawn } from '../../deploy/physics.mjs'
import { createInterface } from 'node:readline'
import { pathToFileURL } from 'node:url'

const signature = p => cells(p).map(([y, x]) => y * 10 + x).sort().join(',')
const actions = ['CW', 'CCW', 'Rot180', 'Left', 'Right', 'SD']

// The controller starts its 350 ms timer at the first *verified* grounded pose.
// Count non-HD inputs still to dispatch at that point, even after a floor kick.
function inspect(o, d) {
  const landing = plan(o, d)
  let p = spawn(o.rows, o.current), tail = 0, sensitive = false
  for (const [i, k] of d.inputs.entries()) {
    const below = fall(o.rows, p)
    if (!below) tail = Math.max(tail, d.inputs.length - 1 - i)
    // One extra gravity step at *any one* input boundary. This is a stress
    // test, not a simulation of Jstris gravity or a reason to skip verification.
    else if (!sensitive) {
      try { plan(o, d, below, i) } catch { sensitive = true }
    }
    p = move(o, p, k)
  }
  return { tail, sensitive, landing }
}

// Bound length by the original shortest route plus two taps. Contact age is
// part of the state. Never change target cells, piece, Hold or preview draws.
function repair(o, d, before) {
  const hold = d.inputs[0] === 'Hold'
  const start = spawn(o.rows, d.piece)
  const wanted = signature(before.landing)
  const queue = [{ p: start, path: hold ? ['Hold'] : [], age: fall(o.rows, start) ? -1 : 0 }]
  const seen = new Set()
  for (const { p, path, age } of queue) {
    if (path.length + 1 > Math.min(40, d.inputs.length + 2)) break
    const id = [p.x, p.y, p.r, age].join()
    if (seen.has(id)) continue
    seen.add(id)
    if (signature(drop(o.rows, p)) === wanted) {
      const candidate = { ...d, inputs: [...path, 'HD'] }
      const after = inspect(o, candidate)
      if (after.tail <= 4 && !after.sensitive) return candidate
    }
    if (age >= 4) continue
    for (const key of actions) {
      let q
      try { q = move(o, p, key) } catch { continue }
      if (q.x === p.x && q.y === p.y && q.r === p.r) continue
      queue.push({ p: q, path: [...path, key],
        age: age >= 0 ? age + 1 : (fall(o.rows, q) ? -1 : 0) })
    }
  }
  return d
}

export function glide(o, d) {
  // A full Hold with the same piece consumes no new draw. In the static
  // model omitting this swap preserves both the landing and the next spawn.
  let candidate = d
  if (o.hold === o.current && d.inputs[0] === 'Hold') {
    const shorter = { ...d, inputs: d.inputs.slice(1) }
    if (!inspect(o, shorter).sensitive) candidate = shorter
  }
  const info = inspect(o, candidate)
  return info.tail >= 5 || info.sensitive ? repair(o, candidate, info) : candidate
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  for await (const line of createInterface({ input: process.stdin })) {
    const { observation: o, decision: d } = JSON.parse(line)
    try {
      const before = inspect(o, d)
      const t = performance.now()
      const g = glide(o, d)
      const ms = performance.now() - t
      const after = inspect(o, g)
      console.log(JSON.stringify([before.tail, before.sensitive, after.tail, after.sensitive,
        g === d ? null : g.inputs, Math.round(ms * 1000)]))
    } catch (err) {
      // Retain any failure as an unavailable turn in the session model.
      console.log(JSON.stringify({ error: err.message }))
    }
  }
}

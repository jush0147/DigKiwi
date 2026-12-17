// Coordinates use (row from bottom, column from left). Do not simulate random draws.
import assert from 'node:assert/strict'
import rules from '../support/guideline.json' with { type: 'json' }

const keys = new Set(['Left', 'Right', 'CW', 'CCW', 'Rot180', 'Hold', 'SD', 'HD'])
export function cells({ piece, r, y, x }) {
  const { coords, width } = rules.minos[piece]
  return coords.map(([i, j]) => {
    for (let k = 0; k < r; k++) [i, j] = [width - 1 - j, i]
    return [i + y, j + x]
  })
}
const valid = (rows, p) =>
  cells(p).every(([y, x]) => y >= 0 && x >= 0 && x < 10 && !(rows[y] & (1 << x)))
export function spawn(rows, piece) {
  const [y, x] = rules.minos[piece].spawn
  const p = { piece, r: 0, y, x }
  // An entirely hidden spawn or deadline cell cannot be authenticated visually.
  assert(valid(rows, p), 'obstructed spawn')
  return p
}
export function fall(rows, p) {
  const below = { ...p, y: p.y - 1 }
  return valid(rows, below) ? below : null
}
export function drop(rows, p) {
  let below
  while ((below = fall(rows, p))) p = below
  return p
}
export function move(o, p, key) {
  if (key === 'Hold') return spawn(o.rows, o.hold ?? o.next[0])
  if (key === 'HD' || key === 'SD') return drop(o.rows, p)
  if (key === 'Left' || key === 'Right') {
    const q = { ...p, x: p.x + (key === 'Left' ? -1 : 1) }
    assert(valid(o.rows, q), 'blocked shift')
    return q
  }
  const turn = { CW: 1, CCW: 3, Rot180: 2 }[key]
  assert(turn, 'unexpected input')
  const r = (p.r + turn) % 4
  const kicks =
    p.piece === 'O'
      ? [[0, 0]]
      : turn === 2
        ? [
            [0, 0],
            [
              [1, 0],
              [0, 1],
              [-1, 0],
              [0, -1],
            ][p.r],
          ]
        : rules.minos[p.piece].kicks[(turn === 1 ? '>' : '<') + r]
  for (const [dy, dx] of kicks) {
    const q = { ...p, r, y: p.y + dy, x: p.x + dx }
    if (valid(o.rows, q)) return q
  }
  throw Error('blocked rotation')
}
function normalized(points) {
  const row = Math.min(...points.map((v) => v[0])),
    col = Math.min(...points.map((v) => v[1]))
  return { row, col, offsets: points.map(([y, x]) => 10 * (y - row) + x - col).sort((a, b) => a - b) }
}
export function plan(o, d, p = spawn(o.rows, o.current), from = 0) {
  assert(
    d.action === 'play' && Array.isArray(d.inputs) && d.inputs.length <= 40 && d.inputs.at(-1) === 'HD',
    'decision',
  )
  assert(Number.isInteger(d.rotation) && d.rotation >= 0 && d.rotation <= 3)
  for (let i = from; i < d.inputs.length; i++) {
    const k = d.inputs[i]
    assert(
      keys.has(k) && (k !== 'Hold' || i === 0) && (k !== 'HD' || i === d.inputs.length - 1),
      'input order',
    )
    p = move(o, p, k)
  }
  assert.equal(p.piece, d.piece)
  const actual = normalized(cells(p))
  assert.deepEqual(
    actual,
    {
      row: d.row,
      col: d.column,
      offsets: normalized(cells({ piece: d.piece, r: d.rotation, x: 0, y: 0 })).offsets,
    },
    'landing mismatch',
  )
  return p
}
export function predict(o, landing) {
  const rows = o.rows.slice()
  for (const [y, x] of cells(landing)) {
    assert(y >= 0 && y < 20 && !(rows[y] & (1 << x)), 'unobservable lock')
    rows[y] |= 1 << x
  }
  const digs = rows.slice(0, o.garbage_rows).filter((m) => m === 1023).length
  assert(digs <= 1)
  const kept = rows.filter((m) => m !== 1023),
    cleared = 20 - kept.length
  const g = o.garbage_rows - digs,
    remaining = o.remaining - digs
  const refill = Math.min(remaining - g, cleared === 0 ? 9 - g : digs && g < 3 ? 1 : 0)
  assert(
    kept.slice(20 - refill).every((m) => m === 0),
    'would cross deadline',
  )
  // null means a newly visible row whose hole was never predicted.
  const expected = [...Array(refill).fill(null), ...kept, ...Array(cleared).fill(0)].slice(0, 20)
  return { expected, remaining, garbage_rows: g + refill, locked: o.locked + 1, cleared, digs, refill }
}
export function afterHold(o, held) {
  return !held
    ? { piece: o.current, hold: o.hold, queue: o.next }
    : { piece: o.hold ?? o.next[0], hold: o.current, queue: o.hold ? o.next : o.next.slice(1) }
}

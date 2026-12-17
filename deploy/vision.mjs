import assert from 'node:assert/strict'
import { cells, spawn, fall, drop } from './physics.mjs'
import { observation } from './engine.mjs'

// Default flat palette. Never "guess nearest" on a new theme.
export const palette = {
  I: [15, 155, 215],
  O: [227, 159, 2],
  T: [175, 41, 138],
  S: [89, 177, 1],
  Z: [215, 15, 55],
  J: [33, 65, 198],
  L: [227, 91, 2],
  G: [153, 153, 153],
}
function color(value) {
  if (value === '0,0,0,0') return '.'
  const v = value.split(',').map(Number)
  assert(v.length === 4 && [128, 255].includes(v[3]), 'unknown opacity ' + value)
  const p = Object.keys(palette).find((k) => palette[k].every((n, i) => Math.abs(n - v[i]) <= 2))
  assert(p, 'unsupported pixel ' + value)
  assert(p !== 'G' || v[3] === 255, 'invalid garbage opacity')
  return v[3] === 128 ? p.toLowerCase() : p
}
function boardColor(value) {
  // The live renderer can paint ghosts as opaque half-RGB pixels. Match
  // only integer rounding of a known piece colour, never grey or a preview.
  if (value.endsWith(',255')) {
    const rgb = value.split(',').map(Number)
    const piece = Object.keys(palette).find(
      (k) =>
        k !== 'G' &&
        palette[k].every((n, i) => Number.isInteger(rgb[i]) && Math.abs(2 * rgb[i] - n) <= 1),
    )
    if (piece) return piece.toLowerCase()
  }
  return color(value)
}
const shapes = {
  O: '.OO..OO.',
  T: '.T..TTT.',
  Z: 'ZZ...ZZ.',
  S: '.SS.SS..',
  J: 'J...JJJ.',
  L: '..L.LLL.',
  I: 'IIII',
}
function preview(data, empty = false) {
  const s = data
    .map(color)
    .join('')
    .replace(/^(?:\.{4})+|(?:\.{4})+$/g, '')
  if (!s && empty) return null
  const p = Object.keys(shapes).find((k) => shapes[k] === s)
  assert(p, 'invalid preview ' + s)
  return p
}
export function decode({ board, next, hold }, remaining) {
  assert(board.length === 200 && hold.length === 16 && next.length === 60, 'frame dimensions')
  assert(Number.isInteger(remaining) && remaining >= 0 && remaining <= 100)
  const grid = Array.from({ length: 20 }, (_, i) =>
    board
      .slice((19 - i) * 10, (20 - i) * 10)
      .map(boardColor)
      .join(''),
  )
  const rows = grid.map((row) =>
    [...row].reduce((m, k, x) => (/[IJLOSTZG]/.test(k) ? m | (1 << x) : m), 0),
  )
  let g = 0
  while (g < 20 && grid[g].includes('G')) {
    assert.equal(grid[g].split('G').length, 10, 'invalid garbage colour')
    g++
  }
  assert(!grid.slice(g).some((r) => r.includes('G')), 'floating garbage')
  return {
    remaining,
    grid,
    rows,
    garbage_rows: g,
    hold: preview(hold, true),
    next: Array.from({ length: 5 }, (_, i) => preview(next.slice(i * 12, i * 12 + 12))),
  }
}

// Match every occupied cell. Vertical descent is the only unsolicited movement
// allowed. A stale pose, DAS repeat, premature lock or hidden piece fails closed.
export function track(frame, rows, start, { exact = false } = {}) {
  for (let p = start; p; p = exact ? null : fall(rows, p)) {
    const active = cells(p).filter(([y]) => y < 20)
    if (!active.length || !active.every(([y, x]) => frame.grid[y]?.[x] === p.piece)) continue
    const merged = rows.slice()
    for (const [y, x] of active) merged[y] |= 1 << x
    if (!merged.every((m, i) => frame.rows[i] === m)) continue
    const shadow = cells(drop(rows, p))
    if (frame.grid.some((line) => /[a-z]/.test(line))) {
      assert(
        shadow.every(
          ([y, x]) =>
            y >= 20 ||
            frame.grid[y][x] === p.piece.toLowerCase() ||
            active.some(([ay, ax]) => ay === y && ax === x),
        ),
        'incomplete ghost',
      )
    }
    assert(
      frame.grid.every((line, y) =>
        [...line].every(
          (k, x) =>
            !/[a-z]/.test(k) ||
            (k === p.piece.toLowerCase() && shadow.some(([a, b]) => a === y && b === x)),
        ),
      ),
      'ghost mismatch',
    )
    return p
  }
  throw Error('unexpected active piece or settled cells')
}
export function readSpawn(f, pred = null, queue = null) {
  const g = f.garbage_rows
  assert(g > 0 && g <= 9, 'no visible garbage')
  const current = queue?.[0] ?? [...f.grid[19]].find((k) => /[IJLOSTZ]/.test(k))
  assert(current, 'no current piece')
  if (!pred) assert(g === 9 && f.remaining === 100 && f.hold === null, 'invalid opening')
  const rows = (pred?.expected ?? Array.from({ length: 20 }, (_, i) => (i < 9 ? null : 0))).map(
    (m, i) =>
      m === null ? [...f.grid[i]].reduce((mask, k, x) => (k === 'G' ? mask | (1 << x) : mask), 0) : m,
  )
  const o = observation({
    current,
    hold: f.hold,
    next: f.next,
    locked: pred?.locked ?? 0,
    remaining: f.remaining,
    garbage_rows: g,
    rows,
  })
  const pose = track(f, rows, spawn(rows, current), { exact: true })
  return { o, pose }
}

// After the last drop the site can hide the counter and paint the entire
// settled field grey. Never accept these colours in a playable observation.
export function terminalRows(raw) {
  if (raw.caption || ![null, 0].includes(raw.remaining) || !raw.board?.includes('106,106,106,255'))
    return null
  assert(raw.board.length === 200, 'terminal dimensions')
  const rows = Array(20).fill(0)
  for (const [i, v] of raw.board.entries()) {
    assert(v === '106,106,106,255' || v === '0,0,0,0', 'mixed terminal pixels')
    if (v === '106,106,106,255') rows[19 - Math.floor(i / 10)] |= 1 << i % 10
  }
  return rows
}

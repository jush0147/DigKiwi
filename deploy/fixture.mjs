// Offline test host ONLY. The live-facing adapter does not import this module.
// Build independent, post-lock snapshots from the released simulator's observations.
import { execFileSync } from 'node:child_process'
import { binary, player } from './engine.mjs'
import { cells, plan } from './physics.mjs'
import assert from 'node:assert/strict'

export function board(o) {
  return o.rows.map((mask, y) =>
    Array.from({ length: 10 }, (_, x) => (!(mask & (1 << x)) ? null : y < o.garbage_rows ? 'G' : 'T')),
  )
}
export function snapshot(o) {
  return {
    type: 'start',
    turn: o.locked,
    remaining: o.remaining,
    hold: o.hold,
    queue: [o.current, ...o.next],
    board: board(o),
  }
}
export function fixture(strategy = 'flux', openingOnly = false) {
  const args = [...player(strategy), '--uniform', '--seed', '15818451016100473251', '--trace']
  if (openingOnly) args.push('--limit', '1')
  const records = execFileSync(binary('play'), args, {
    encoding: 'utf8',
    windowsHide: true,
    maxBuffer: 8 * 1024 * 1024,
  })
    .trim()
    .split('\n')
    .map((x) => JSON.parse(x))
  const summary = records.pop()
  assert.equal(summary.status, openingOnly ? 'limit' : 'finish')
  const turns = records.map(({ observation, decision }) => ({
    observation,
    decision,
    frame: snapshot(observation),
  }))
  // The simulator emits no terminal snapshot. Derive the final board separately;
  // this test is not independent evidence about a Jstris terminal event.
  if (openingOnly) return { turns }
  const { observation: o, decision: d } = turns.at(-1)
  const final = board(o)
  for (const [y, x] of cells(plan(o, d))) final[y][x] = d.piece
  const kept = final.filter((row) => row.includes(null))
  while (kept.length < 20) kept.push(Array(10).fill(null))
  return { turns, finish: { type: 'finish', turn: summary.pieces, remaining: 0, board: kept } }
}

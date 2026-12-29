// The best strategy of Astra 2's fixed board (#337, #338), as a table from what may be seen to the next keys. From evidence/keys.xz: its 7,256 successful continuations.
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { move, predict, spawn } from '../../deploy/physics.mjs'
const NAMES = { r: 'Right', l: 'Left', '>': 'CW', '<': 'CCW', 2: 'Rot180', v: 'SD', '!': 'HD', H: 'Hold' }
export const START = { current: 'S', hold: 'L', next: [...'JILTI'], locked: 73, remaining: 60, garbage_rows: 3, rows: [895, 767, 1007, 513, ...Array(16).fill(0)] }
export const see = (keys, pieces, holes, n, dug, g) => keys.join(' ') + '|' + pieces.slice(0, Math.min(9, n + 6)) + '|' + holes.slice(0, Math.min(7, dug + g))
/** One lock of `o` by keys; `holes` are all of the world's, `pieces` too. */
export function step(o, inputs, pieces, holes, n) {
  let p = spawn(o.rows, o.current); for (const k of inputs) p = move(o, p, k)
  const r = predict(o, p), dug = 60 - o.remaining, seen = dug + o.garbage_rows; let at = seen
  const nulls = r.expected.filter((m) => m === null).length, fresh = Array.from({ length: nulls }, () => 1023 ^ (1 << Number(holes[at++]))).reverse()
  const rows = r.expected.map((m) => (m === null ? fresh.shift() : m))
  return { current: pieces[n + 1], hold: inputs[0] === 'Hold' ? o.current : o.hold, next: [...pieces.slice(n + 2, n + 7)], locked: r.locked, remaining: r.remaining, garbage_rows: r.garbage_rows, rows }
}
export function table(file) {
  const T = new Map(); let games = 0
  for (const l of readFileSync(file, 'utf8').trim().split('\n')) {
    const x = JSON.parse(l), done = []; let o = START; const at = []
    x.keys.forEach((k, n) => {
      const s = see(done, x.pieces, x.garbage, n, 60 - o.remaining, o.garbage_rows), inputs = [...k].map((c) => NAMES[c]); assert(inputs.every(Boolean))
      assert.equal(T.get(s) ?? k, k); T.set(s, k); o = step(o, inputs, x.pieces, x.garbage, n); done.push(k); at.push(60 - o.remaining)
    })
    assert(at.length <= 9 && at[5] >= 5 && at[7] >= 6 && at.at(-1) === 7, x.tag); games++
  }
  return { T, games, inputs: (k) => [...k].map((c) => NAMES[c]) }
}
if (process.argv[1].endsWith('policy.mjs')) { const { T, games } = table('keys.jsonl'); console.log(games, 'continuations replayed, all in time;', T.size, 'situations') }

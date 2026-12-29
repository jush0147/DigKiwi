// boards.mjs DIR > boards.tsv     The boards after Wide's lock and after the replaced lock, for every changed game of the blind test of #352. DIR: research/visible_cost/blind at f898e2bc.
// One line a board: game, name, rows dug by the lock, the board as JSON. Both saw the same next piece and the same next hole.
import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
const open = (f) => gunzipSync(readFileSync(`${process.argv[2]}/${f}.gz`)).toString()
for (let i = 0; i < 64; i++) {
  const id = String(i).padStart(2, '0'), wide = open(id + '.jsonl').trim().split('\n').map((l) => JSON.parse(l)), [swap, sub] = JSON.parse(open(id + '.json'))
  if (!swap) continue
  const at = wide.findIndex((x) => x.observation?.locked === swap.t), before = wide[at].observation, a = wide[at + 1].observation, b = sub.trace[1][0]
  assert.deepEqual(sub.trace[0][0], before); assert.equal(a.locked, swap.t + 1); assert.equal(b.locked, swap.t + 1)
  assert.equal(a.next.at(-1), b.next.at(-1)); assert.notDeepEqual([a.rows, a.hold], [b.rows, b.hold])
  for (const [name, o] of [['wide', a], ['swap', b]]) console.log([i, name, before.remaining - o.remaining, JSON.stringify(o)].join('\t'))
}

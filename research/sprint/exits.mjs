// exits.mjs SEED COUNT KEYS HANDOFF     The boards that Astra 2's best strategy (#338) could leave by other last two locks with the same short result (#350), to be priced. KEYS: the 7,256 continuations, HANDOFF: evidence/handoff
// of #350, same order. One line a board: world, name, rows dug, locks, columns of the next hole it can dig (#350), the board as JSON. Names: kept (the strategy's own), then other boards by number, and wide (V2 Wide 48 Net all the way).
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { engine } from '../../deploy/engine.mjs'
import { START, step, table } from './policy.mjs'
const [seed, count] = process.argv.slice(2, 4).map(Number), read = (f) => readFileSync(f, 'utf8').trim().split('\n').map((l) => JSON.parse(l))
const games = read(process.argv[4]), other = read(process.argv[5]), { inputs } = table(process.argv[4]), e = engine('wide_v2_48_net'); assert.equal(games.length, other.length)
let s = seed | 0
const rnd = () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]] } return a.join('') }
const order = games.map((_, i) => i); shuffle(order)
for (const w of order.slice(0, count)) {
  const x = games[w], n = x.keys.length, pieces = x.pieces.slice(0, 10) + shuffle([...'IOTSZJL']) + shuffle([...'IOTSZJL']); let holes = x.garbage.slice(0, 7)
  while (holes.length < 40) { const h = String(Math.floor(rnd() * 10)); if (h !== holes.at(-1)) holes += h }
  const play = (keys) => keys.reduce((o, k, i) => step(o, inputs(k), pieces, holes, i), START), seen = new Map(), say = (name, o, mask) => console.log([w, name, 60 - o.remaining, n, mask, JSON.stringify(o)].join('\t'))
  const boards = [[other[w][0], x.keys.slice(-2)], ...other[w].at(-1)].map(([mask, last]) => [mask, play([...x.keys.slice(0, -2), ...last])])
  for (const [mask, o] of boards) { const k = JSON.stringify(o.rows); if (seen.has(k)) continue; assert.equal(o.remaining, 53); assert.equal(o.hold, boards[0][1].hold); say(seen.size ? 'b' + seen.size : 'kept', o, mask); seen.set(k, 1) }
  assert.equal(seen.size, other[w].at(-1).length)
  let o = START; for (let i = 0; i < n; i++) o = step(o, (await e.decide(o, 60000)).inputs, pieces, holes, i); say('wide', o, -1)
}
e.stop()

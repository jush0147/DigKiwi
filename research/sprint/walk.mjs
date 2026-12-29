// walk.mjs SEED FROM STEP COUNT     Both players from the fixed board through the same nine pieces and holes. `astra`: the best strategy for the deadline as long as it can still make it, then V2 Wide 48 Net.
// `wide`: V2 Wide 48 Net all the way. One line a world and player: world, player, rows dug by lock 6, 8 and 9, locks by the table, whether the deadlines were met, the board after nine locks as JSON.
import { engine } from '../../deploy/engine.mjs'
import { START, see, step, table } from './policy.mjs'
const [seed, from, by, count] = process.argv.slice(2).map(Number)
const { T, inputs } = table(new URL('./keys.jsonl', import.meta.url)), e = engine('wide_v2_48_net')
for (let w = from; w < count; w += by) {
  let s = (Math.imul(w + 1, 0x9e3779b1) ^ seed) | 0
  const rnd = () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]] } return a.join('') }
  const pieces = 'SJILTI' + shuffle([...'JOSZ']) + shuffle([...'IOTSZJL']) + shuffle([...'IOTSZJL']); let holes = '4872'
  while (holes.length < 40) { const h = String(Math.floor(rnd() * 10)); if (h !== holes.at(-1)) holes += h }
  for (const who of ['astra', 'wide']) {
    let o = START, by = 0; const done = [], at = []
    for (let n = 0; n < 9; n++) {
      const k = who === 'astra' && by === n ? T.get(see(done, pieces, holes, n, 60 - o.remaining, o.garbage_rows)) : undefined
      if (k) by++
      o = step(o, k ? inputs(k) : (await e.decide(o, 60000)).inputs, pieces, holes, n); done.push(k ?? '-'); at.push(60 - o.remaining)
    }
    console.log([w, who, at[5], at[7], at[8], by, Number(at[5] >= 5 && at[7] >= 6 && at[8] >= 7), JSON.stringify(o)].join('\t'))
  }
}
e.stop()

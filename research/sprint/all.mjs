// The table alone over all 17,496 worlds, equal weights: 7,256 of them must be in time.
import { START, see, step, table } from './policy.mjs'
const { T, inputs } = table('keys.jsonl'); let n = 0, ok = 0; const at = {}
const perms = (a) => a.length < 2 ? [a] : a.flatMap((x, i) => perms([...a.slice(0, i), ...a.slice(i + 1)]).map((r) => [x, ...r]))
for (const p of perms([...'JOSZ'])) for (let s = 0; s < 10; s++) for (let t = 0; t < 10; t++) for (let q = 0; q < 10; q++) {
  if (s === 2 || t === s || q === t) continue
  const pieces = 'SJILTI' + p.join('') + 'IJLOSTZ'; let holes = `4872${s}${t}${q}`; while (holes.length < 40) holes += (Number(holes.at(-1)) + 3) % 10
  let o = START, k, i = 0; const done = [], d = []
  while (i < 9 && (k = T.get(see(done, pieces, holes, i, 60 - o.remaining, o.garbage_rows)))) { o = step(o, inputs(k), pieces, holes, i++); done.push(k); d.push(60 - o.remaining) }
  n++; at[i] = (at[i] ?? 0) + 1; if (d[5] >= 5 && d[7] >= 6 && d.at(-1) >= 7) ok++
}
console.log(n, ok, (ok / n).toFixed(4), JSON.stringify(at))

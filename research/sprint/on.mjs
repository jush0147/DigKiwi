// on.mjs FROM STEP LOCKS < walks     Checks the price by play: V2 Wide 48 Net goes on for LOCKS locks from both boards, with the same new pieces and holes. World, rows by astra, rows by wide (the nine locks included).
import { readFileSync } from 'node:fs'
import { engine } from '../../deploy/engine.mjs'
import { step } from './policy.mjs'
const [from, by, locks] = process.argv.slice(2).map(Number), e = engine('wide_v2_48_net'), W = {}
for (const l of readFileSync('walks.tsv', 'utf8').trim().split('\n')) { const v = l.split('\t'); (W[v[0]] ??= {})[v[1]] = JSON.parse(v[7]) }
const L = Object.entries(W).filter(([, x]) => JSON.stringify(x.astra) !== JSON.stringify(x.wide)); let i = 0
for (const [w, x] of L) {
  if (i++ % by !== from) continue
  let s = (Math.imul(Number(w) + 1, 0x85ebca6b) ^ 0x5bd1e995) | 0
  const rnd = () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]] } return a.join('') }
  // Nine locks on, the pieces 10 to 16 of a world are one bag, of which the first five are in sight (the fixed board's bag of four came before them).
  const old = x.wide.current + x.wide.next.join(''), left = [...'IOTSZJL'].filter((c) => !old.slice(1).includes(c)); let more = shuffle(left)
  while (more.length < locks + 10) more += shuffle([...'IOTSZJL'])
  const out = []
  const holes = (o) => { const top = o.rows.slice(0, o.garbage_rows).reverse().map((r) => String(Math.log2(1023 ^ r))); return top }
  // One list of holes for both, counted from the top of the game: the deeper look wins, then new ones.
  const da = 60 - x.astra.remaining, dw = 60 - x.wide.remaining, all = []; holes(x.astra).forEach((h, i) => { all[da + i] = h }); holes(x.wide).forEach((h, i) => { all[dw + i] ??= h })
  for (let i = Math.min(da, dw); i < 60; i++) if (all[i] === undefined) { let h; do h = String(Math.floor(rnd() * 10)); while (h === all[i - 1] || h === all[i + 1]); all[i] = h }
  for (const who of ['astra', 'wide']) {
    let o = x[who]
    for (let n = 0; n < locks; n++) o = step(o, (await e.decide(o, 60000)).inputs, old + more, all, n)
    out.push(60 - o.remaining)
  }
  console.log([w, ...out].join('\t'))
}
e.stop()

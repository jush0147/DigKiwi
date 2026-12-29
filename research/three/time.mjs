// OFFLINE. How long the players of research/opus/console-three think on this computer. Simulated games only: no browser, no account, no network.
// node time.mjs PLAY [WHOLE [SHORT [THREADS]]]    PLAY is digkiwi-play, WHOLE and SHORT are how many games to play to the end and with Bound 165
import { execFileSync } from 'node:child_process'
import { cpus } from 'node:os'

const [exe, whole = '3', short = '12', threads = '6'] = process.argv.slice(2)
const base = ['--strategy', 'wide_v2', '--samples', '4', '--threads', threads, '--leaf', '--trace']
const play = (seed, args) => {
  const rows = execFileSync(exe, [...base, ...args, '--seed', String(seed)], { encoding: 'utf8', windowsHide: true, maxBuffer: 1 << 26 }).trim().split(/\r?\n/).map((l) => JSON.parse(l))
  return { end: rows.at(-1), locks: rows.filter((r) => r.wall_us !== undefined).map((r) => ({ ms: r.wall_us / 1000, at: JSON.stringify(r.observation), n: r.observation.locked })) }
}
const mean = (v) => v.reduce((a, b) => a + b, 0) / v.length
const show = (name, v) => {
  v.sort((a, b) => a - b)
  const q = (p) => v[Math.ceil(p * v.length) - 1].toFixed(0)
  console.log(`  ${name.padEnd(24)} ${String(v.length).padStart(5)} locks  mean ${mean(v).toFixed(1)} ms  half ${q(0.5)}  95% ${q(0.95)}  longest ${q(1)}  over 250 ms ${((100 * v.filter((x) => x > 250).length) / v.length).toFixed(1)}%`)
}
const run = (title, seeds, modes) => {
  if (!seeds.length) return modes.map(() => [])
  const got = modes.map(() => []), ends = modes.map(() => [])
  // Another player starts each time, so that a computer that warms up is fair to all.
  for (const [k, seed] of seeds.entries())
    for (let i = 0; i < modes.length; i++) {
      const j = (i + k) % modes.length, g = play(seed, modes[j][1])
      got[j].push(g.locks)
      ends[j].push(`${g.end.status}@${g.end.pieces ?? g.locks.length}`)
    }
  console.log(title)
  modes.forEach(([name], j) => show(name, got[j].flat().map((x) => x.ms)))
  modes.forEach(([name], j) => console.log(`  ${name}: ${ends[j].join(' ')}`))
  return got
}
const list = (from, n) => Array.from({ length: Number(n) }, (_, i) => from + i)
console.log(`${cpus()[0].model.trim()}, ${cpus().length} threads, players use ${threads}`)
run('Whole games', list(9601, whole), [['Net', []], ['Trial, new', ['--trial-wide']], ['Trial, now', ['--trial']]])
const net = ['--bound', '165'], luck = [...net, '--patience', '177:2500'], leave = ['--leave', '4:10']
const [a, b] = run('Bound 165', list(9701, short), [['Net', net], ['Net, leaving', [...net, ...leave]], ['Luck, leaving', [...luck, ...leave]]])
// The same boards with and without the look that leaving needs.
const extra = [], early = []
a.forEach((g, k) => g.forEach((x, i) => { const y = b[k][i]; if (y && y.at === x.at) (x.n < 32 ? early : extra).push(y.ms - x.ms) }))
for (const [name, v] of [['before lock 32', early], ['from lock 32 on', extra]]) if (v.length) console.log(`  leaving costs ${mean(v).toFixed(1)} ms a lock ${name} (${v.length} same boards)`)

// OFFLINE. How long the parts of research/opus/all-in think on this computer. Simulated games only: no browser, no account, no network.
// node time.mjs PLAY now|whole|end|luck|clock|even [GAMES [THREADS]]    PLAY is digkiwi-play
import { execFileSync } from 'node:child_process'
import { cpus } from 'node:os'

const [exe, part = 'whole', games = '3', threads = '6'] = process.argv.slice(2)
const base = ['--strategy', 'wide_v2', '--samples', '4', '--threads', threads, '--leaf', '--trace']
const all = ['--even', '--fill', '--steady', '100']
const play = (seed, args) => {
  const rows = execFileSync(exe, [...base, ...args, '--seed', String(seed)], { encoding: 'utf8', windowsHide: true, maxBuffer: 1 << 26 }).trim().split(/\r?\n/).map((l) => JSON.parse(l))
  return { end: rows.at(-1), locks: rows.filter((r) => r.wall_us !== undefined).map((r) => ({ ms: r.wall_us / 1000, rows: r.observation.remaining })) }
}
const show = (name, v) => {
  if (!v.length) return
  v.sort((a, b) => a - b)
  const q = (p) => v[Math.ceil(p * v.length) - 1].toFixed(0)
  console.log(`  ${name.padEnd(30)} ${String(v.length).padStart(5)} locks  mean ${(v.reduce((a, b) => a + b, 0) / v.length).toFixed(1)} ms  half ${q(0.5)}  95% ${q(0.95)}  longest ${q(1)}  over 250 ms ${v.filter((x) => x > 250).length}`)
}
const parts = {
  // The build that is installed today, which knows none of the new options. The same openings as `whole`.
  now: [9801, [['Net, installed', []], ['Trial, installed', ['--trial-wide']]]],
  whole: [9801, [['Net, now', ['--even']], ['joined, clock 100 ms', all], ['joined, no clock', ['--even', '--fill', '--steady', '0']]]],
  end: [9821, [['end 1x', ['--even']], ['end 2x', ['--even', '--end-width', '2']], ['end 4x', ['--even', '--end-width', '4']]]],
  luck: [9841, [['Luck, now', ['--bound', '165', '--leave', '4:5', '--patience', '177:2500']], ['cheap trials, then Luck', ['--bound', '165', '--leave', '4:5', '--patience', '177:2500', '--steady', '100']]]],
  // Luck up to where it begins to think, with shorter clocks for the cheap trials. The thirteen openings of `luck` that never get there.
  clock: [9841, [0, 40, 60, 80, 100].map((ms) => [ms ? `clock ${ms} ms` : 'Luck, now', ['--bound', '165', '--leave', '4:5', '--patience', '177:2500', ...(ms ? ['--steady', String(ms)] : [])]])],
  // The joined player with shorter clocks, whole games.
  even: [9801, [60, 80].map((ms) => [`joined, clock ${ms} ms`, ['--even', '--fill', '--steady', String(ms)]])],
}
const [from, modes] = parts[part], got = modes.map(() => []), ends = modes.map(() => [])
// Another player starts each time, so that a computer that warms up is fair to all.
for (let k = 0; k < Number(games); k++)
  for (let i = 0; i < modes.length; i++) {
    const j = (i + k) % modes.length, g = play(from + k, modes[j][1])
    got[j].push(...g.locks)
    ends[j].push(`${g.end.status}@${g.end.pieces ?? g.locks.length}`)
  }
console.log(`${cpus()[0].model.trim()}, ${cpus().length} threads, players use ${threads}; ${part}, ${games} games each`)
modes.forEach(([name], j) => {
  if (part !== 'end') show(name, got[j].map((x) => x.ms))
  if (!['luck', 'clock'].includes(part)) show(name + ', last 12 rows', got[j].filter((x) => x.rows <= 12).map((x) => x.ms))
  if (part !== 'end') show(name + ', before', got[j].filter((x) => x.rows > 12).map((x) => x.ms))
  console.log(`    ${ends[j].join(' ')}`)
})

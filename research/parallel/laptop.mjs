// Offline speed test of 48 against 12 sampled futures. No browser, no account, no network.
// node research/parallel/laptop.mjs [GAMES]   after building digkiwi-play
import { execFileSync } from 'node:child_process'
import { cpus } from 'node:os'
import { join } from 'node:path'

const games = Number(process.argv[2] ?? 3)
if (!Number.isInteger(games) || games < 1) throw Error('GAMES must be a positive whole number')
const exe = join(import.meta.dirname, '../../target/release', 'digkiwi-play' + (process.platform === 'win32' ? '.exe' : ''))
const modes = [
  ['12 組，1 核（現行）', 1, 1],
  ['48 組，1 核', 4, 1],
  ['48 組，2 核', 4, 2],
  ['48 組，4 核', 4, 4],
  ['48 組，8 執行緒', 4, 8],
].map(([name, samples, threads]) => ({ name, samples, threads, ms: [], pieces: [] }))
console.log(`${cpus()[0].model.trim()}，${cpus().length} 個執行緒，每種 ${games} 局`)
for (let seed = 1; seed <= games; seed++)
  for (let i = 0; i < modes.length; i++) {
    // Rotate the order, so that a warm laptop does not always slow the same mode.
    const m = modes[(i + seed) % modes.length]
    const args = ['--strategy', 'wide_v2', '--seed', String(seed), '--trace', '--samples', String(m.samples), '--threads', String(m.threads)]
    const out = execFileSync(exe, args, { encoding: 'utf8', windowsHide: true, maxBuffer: 16 * 1024 * 1024 })
    for (const x of out.trim().split(/\r?\n/).map((l) => JSON.parse(l)))
      if (x.wall_us !== undefined) m.ms.push(x.wall_us / 1000)
      else m.pieces.push(x.status === 'finish' ? x.pieces : x.status)
    console.log(`  第 ${seed} 局 ${m.name}：${m.pieces.at(-1)} 顆`)
  }
console.log('\n每手思考毫秒數')
for (const m of modes) {
  const v = m.ms.sort((a, b) => a - b)
  const p = (q) => v[Math.ceil(q * v.length) - 1].toFixed(0)
  const mean = (v.reduce((a, b) => a + b, 0) / v.length).toFixed(0)
  const late = v.filter((x) => x > 250).length
  console.log(`${m.name}：平均 ${mean}，95% 在 ${p(0.95)} 以內，最久 ${p(1)}，超過 250 毫秒 ${late}/${v.length} 手`)
}
const same = modes.slice(1).every((m) => String(m.pieces) === String(modes[1].pieces))
console.log(`\n48 組各種核心數的顆數${same ? '完全相同，正常' : '不一致，請回報'}。這幾局只能看速度，看不出強弱。`)

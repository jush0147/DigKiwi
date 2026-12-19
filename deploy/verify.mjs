import { execFileSync } from 'node:child_process'
import { gunzipSync } from 'node:zlib'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { cpus } from 'node:os'
import assert from 'node:assert/strict'
import { binary, engine, root } from './engine.mjs'

const dir = root + '/deploy/local/six-strategy'
mkdirSync(dir, { recursive: true })
const parse = (s) =>
  s
    .trim()
    .split(/\r?\n/)
    .map((l) => JSON.parse(l))
const seed = '15818451016100473251'
const ref = readFileSync(root + '/research/neon_baseline/results/' + seed + '.jsonl.gz')
const sha = (b) => createHash('sha256').update(b).digest('hex')
const expected = parse(gunzipSync(ref).toString()).slice(1, -1)
const trace = execFileSync(
  binary('play'),
  ['--seed', seed, '--uniform', '--strategy', 'flux', '--trace'],
  { encoding: 'utf8', windowsHide: true },
)
const turns = parse(trace)
const end = turns.pop()
assert.equal(end.status, 'finish')
assert.equal(end.cleared, 100)
assert.equal(end.pieces, 159)
assert.equal(turns.length, 159)
assert.equal(expected.length, 159)
let keys = 0
for (const [i, { observation: o, decision: d }] of turns.entries()) {
  const r = expected[i]
  assert.deepEqual(o, {
    current: r.cur,
    next: r.q,
    hold: r.hold,
    locked: r.turn,
    rows: r.rows,
    remaining: r.remaining,
    garbage_rows: r.g,
  })
  assert.deepEqual(
    [d.piece, d.row, d.column, d.rotation, d.inputs[0] === 'Hold'],
    r.selected.slice(0, 5),
  )
  assert.deepEqual(d.inputs, [...r.path.slice(1, -1).split(', ').filter(Boolean), 'HD'])
  keys += d.inputs.length
}
assert.equal(keys, 729)
writeFileSync(dir + '/flux.jsonl', trace)
const report = {
  date: new Date().toISOString(),
  cpu: cpus()[0].model,
  node: process.version,
  platform: process.platform,
  arch: process.arch,
  sha256: {
    reference: sha(ref),
    play: sha(readFileSync(binary('play'))),
    decide: sha(readFileSync(binary('decide'))),
  },
  reproduction: { ...end, keys, matched: turns.length },
  latency_ms: {},
  commands: {},
}
console.log(report)
const save = () => writeFileSync(dir + '/windows.json', JSON.stringify(report, null, 2) + '\n')
save()
// Preserve the original six-arm workload. The V2 benchmark lives in verify-v2.mjs.
for (const strategy of ['flux', 'kite', 'tilt', 'wide', 'pivot', 'bc4']) {
  const bot = engine(strategy)
  const raw = []
  report.commands[strategy] = []
  try {
    await bot.decide(turns[0].observation)
    for (const { observation: o, decision: d } of turns) {
      const start = performance.now()
      const result = await bot.decide(o, 120000)
      raw.push(Number((performance.now() - start).toFixed(3)))
      assert.equal(result.action, 'play')
      report.commands[strategy].push(result.inputs)
      if (strategy === 'flux') assert.deepEqual(result, d)
      if (raw.length % 20 === 0) console.log(strategy, raw.length)
    }
    const sorted = raw.toSorted((a, b) => a - b)
    const p = (q) => sorted[Math.ceil(q * sorted.length) - 1]
    const summary = {
      n: raw.length,
      p50: p(0.5),
      p95: p(0.95),
      p99: p(0.99),
      max: p(1),
      over250: raw.filter((x) => x > 250).length,
    }
    console.log(strategy, summary)
    report.latency_ms[strategy] = { ...summary, raw }
    save()
  } finally {
    bot.stop()
  }
}

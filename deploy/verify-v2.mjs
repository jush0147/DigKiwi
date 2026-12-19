// Offline only. Native simulator checks and the production JSON Lines boundary.
// Nothing here is imported by the launcher, browser driver or decision process.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { cpus } from 'node:os'
import { binary, engine, root } from './engine.mjs'
import { plan } from './physics.mjs'
import { examples, pairedTrace } from './v2-fixture.mjs'

const dir = join(root, 'target', 'v2-check')
mkdirSync(dir, { recursive: true })
const sha = (name) =>
  createHash('sha256')
    .update(readFileSync(binary(name)))
    .digest('hex')
const report = {
  offline: true,
  pairedReference: '2aacb765',
  cpu: cpus()[0].model.trim(),
  platform: process.platform,
  arch: process.arch,
  node: process.version,
  sha256: { decide: sha('decide'), play: sha('play') },
  matches: [],
  latency_ms: {},
}
const sample = []
// Reference verification runs separately from timing. Include the first draw
// in addition to high-performing openings, with exactly the same positions for each arm.
for (const [strategy, seed, pieces, keys, digs_at_161, paths_hash] of examples) {
  const turns = pairedTrace(strategy, seed)
  report.matches.push({ strategy, seed, pieces, keys, digs_at_161, paths_hash })
  console.log('matched', strategy, seed, pieces, keys, paths_hash)
  if (strategy === 'wide_v2') sample.push(turns)
}
function summarize(raw) {
  const sorted = raw.toSorted((a, b) => a - b)
  const p = (q) => sorted[Math.ceil(q * sorted.length) - 1]
  return {
    n: raw.length,
    mean: +(raw.reduce((a, b) => a + b, 0) / raw.length).toFixed(3),
    p50: p(0.5),
    p95: p(0.95),
    p99: p(0.99),
    max: p(1),
    over250: raw.filter((t) => t > 250).length,
  }
}
const arms = ['wide', 'wide_v2', 'convert']
const times = Object.fromEntries(arms.map((s) => [s, []]))
for (const [i, turns] of sample.entries()) {
  // Rotate the order across games. Time one persistent child at a time.
  for (let j = 0; j < arms.length; j++) {
    const strategy = arms[(i + j) % arms.length],
      bot = engine(strategy)
    try {
      await bot.decide(turns[0].observation)
      for (const { observation: o, decision: expected } of turns) {
        const before = performance.now()
        const result = await bot.decide(o, 10000)
        times[strategy].push(+(performance.now() - before).toFixed(3))
        assert.equal(result.action, 'play')
        plan(o, result)
        if (strategy === 'wide_v2') assert.deepEqual(result, expected)
      }
      console.log('checked', i + 1, strategy, turns.length)
    } finally {
      bot.stop()
    }
  }
}
for (const [strategy, raw] of Object.entries(times)) {
  report.latency_ms[strategy] = summarize(raw)
  console.log(strategy, report.latency_ms[strategy])
}
writeFileSync(join(dir, 'latency.json'), JSON.stringify({ ...report, raw_ms: times }, null, 2) + '\n')

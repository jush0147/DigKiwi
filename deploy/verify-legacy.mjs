// Compare the old policy paths without reading any account, game log or replay.
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { binary } from './engine.mjs'

const { legacy } = JSON.parse(readFileSync(new URL('./v2-windows.json', import.meta.url), 'utf8'))
for (const [strategy, expected] of Object.entries(legacy.traces)) {
  const args = ['--strategy', strategy, '--uniform', '--seed', legacy.uniform, '--trace']
  if (expected.status === 'limit') args.push('--limit', String(expected.pieces))
  const records = execFileSync(binary('play'), args, { encoding: 'utf8', windowsHide: true })
    .trim()
    .split(/\r?\n/)
    .map((line) => {
      const { wall_us, ...record } = JSON.parse(line)
      return record
    })
  const sha256 = createHash('sha256').update(JSON.stringify(records)).digest('hex')
  const { status, pieces } = records.pop()
  const keys = records.reduce((n, t) => n + t.decision.inputs.length, 0)
  assert.deepEqual({ status, pieces, keys, sha256 }, expected, strategy)
  console.log(strategy, status, pieces, keys, 'matched', legacy.baseline)
}

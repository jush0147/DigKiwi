import test from 'node:test'
import assert from 'node:assert/strict'
import { ReplayTracker, reconcile } from './result.mjs'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

test('the actual live CLI loads safely without any launch flags', () => {
  const path = fileURLToPath(new URL('./live.mjs', import.meta.url))
  assert.match(
    execFileSync(process.execPath, [path], { encoding: 'utf8', windowsHide: true }),
    /Disarmed/,
  )
})

test('one matching grey result requires a fresh official link, even across F4 and alternate slash forms', () => {
  const a = 'https://jstris.jezevec10.com/replay/133'
  const b = 'https://jstris.jezevec10.com/replay/144'
  const t = new ReplayTracker()
  t.remember([a])
  const pending = { status: 'awaiting_replay', candidate: 172, elapsed_ms: 46287 }
  assert.equal(
    reconcile(pending, t.take([a + '/', b + '?other', 'https://example.org/replay/144'])),
    pending,
  )
  const confirmed = reconcile(pending, t.take([a, b, b]))
  assert.equal(confirmed.locked, 172)
  assert.equal(confirmed.remaining, 0)
  assert.equal(confirmed.elapsed_ms, 46287)
  assert.equal(confirmed.status, 'finish')
  assert.equal(t.take([b + '/']), undefined)
  const other = { status: 'operation', candidate: 171 }
  assert.equal(reconcile(other, b), other)
  assert.equal(reconcile({ status: 'awaiting_replay' }, b).status, 'awaiting_replay')
  assert.throws(() => new ReplayTracker().take([a, b]), /ambiguous/)
})

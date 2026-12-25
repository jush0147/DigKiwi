import test from 'node:test'
import assert from 'node:assert/strict'
import { statistics, archive } from './stats.mjs'
import { mkdtempSync, writeFileSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'
import { Desk } from './desk.mjs'
test('an interrupted wait counts once across launches and cannot transfer to another batch', () => {
  const dir = mkdtempSync(join(tmpdir(), 'Kiwi wait ')),
    id = randomUUID(),
    batch = randomUUID()
  const file = join(dir, id + '.jsonl')
  writeFileSync(
    file,
    [
      { event: 'session', offline: false, id, batch, strategy: 'pivot' },
      { event: 'start', ms: 2 },
      { event: 'game', status: 'topout', ms: 2000 },
    ]
      .map((x) => JSON.stringify(x))
      .join('\n'),
  )
  for (const b of [batch, batch, randomUUID()]) {
    writeFileSync(file + '.wait.json', JSON.stringify({ batch: b, id, waitMs: 9000 }))
    assert.equal(statistics(new Desk({ dir }).records()).all.runtimeMs, b === batch ? 11000 : 2000)
  }
})
test('use exact playback duration and stable best ordering for equal piece counts', () => {
  const a = {
    id: 'a',
    entered: true,
    strategy: 'kite',
    locked: 171,
    review: { locked: 172, time: '46.287', pps: 3.72 },
  }
  const b = { ...a, id: 'b', review: { locked: 172, time: '1:26.000', pps: 2 } }
  for (const rows of [
    [a, b],
    [b, a],
  ]) {
    const s = statistics(rows).all
    assert.equal(s.best.id, 'a')
    assert.equal(s.playingMs, 132287)
  }
})
test('thresholds are inclusive, strategy histories independent, unconfirmed games excluded', () => {
  const rows = [161, 165, 170, 175, 181].map((n, i) => ({
    entered: true,
    id: randomUUID(),
    strategy: i === 4 ? 'wide' : 'pivot',
    status: 'finish',
    locked: n,
    cleared: 100,
    ms: 60000,
    runMs: 60000,
  }))
  for (const status of ['topout', 'bound', 'operation', 'awaiting_replay', 'stop'])
    rows.push({ ...rows[0], locked: 100, cleared: 57, status, slow: status === 'bound' })
  rows.push({ ...rows[0], status: 'preflight', entered: false })
  const { all, wide, pivot } = statistics(rows)
  assert.deepEqual(Object.values(all.hits), [1, 2, 3, 4])
  assert.deepEqual(
    [all.starts, all.finishes, all.operation, all.topout, all.bound, all.stopped, all.pending],
    [10, 5, 1, 1, 1, 1, 1],
  )
  assert.equal(all.startsPerHour, 60)
  assert.equal(all.finishesPerHour, 30)
  assert.equal(wide.best.locked, 181)
  assert.equal(pivot.best.locked, 161)
  assert.equal(all.histogram[175], 1)
})
test('reopening reads original logs once each, archives PB replay with raw bytes and rejects substitutions', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'Kiwi stats ')),
    id = randomUUID()
  const replay = 'https://jstris.jezevec10.com/replay/142'
  const text = [
    { event: 'session', id, strategy: 'kite', offline: false, pps: 4 },
    { event: 'start', ms: 5 },
    { event: 'opening', ms: 90 },
    { event: 'lock', locked: 171, remaining: 1, ms: 46000 },
    { event: 'terminal_attempt' },
    { event: 'replay', replay },
    { event: 'game', status: 'finish', locked: 172, remaining: 0, elapsed_ms: 46287, ms: 49000 },
  ]
    .map((e) => JSON.stringify(e))
    .join('\n')
  writeFileSync(join(dir, id + '.jsonl'), text)
  for (let i = 0; i < 2; i++) {
    const data = await new Desk({ dir }).dispatch('init')
    assert.equal(data.stats.all.starts, 1)
    assert.equal(data.stats.kite.best.locked, 172)
    assert.equal(data.stats.all.best.replay, replay)
    assert.equal(readFileSync(join(dir, 'best', id + '.jsonl'), 'utf8'), text)
  }
  writeFileSync(join(dir, id + '.jsonl'), text + '\n')
  assert.throws(() => archive(dir, new Desk({ dir }).records()), /校驗/)
})

test('original Wide, V2 Wide, V2 Wide 48, V2 Wide 48 Net and Convert keep distinct PB and strategy histories', () => {
  const rows = ['wide', 'wide_v2', 'convert', 'wide_v2_48', 'wide_v2_48_net'].map((strategy, i) => ({
    id: randomUUID(),
    strategy,
    entered: true,
    cleared: 100,
    status: 'finish',
    locked: [172, 165, 167, 170, 169][i],
    ms: 50000,
    runMs: 51000,
  }))
  const data = statistics(rows)
  for (const r of rows) {
    assert.equal(data[r.strategy].starts, 1)
    assert.equal(data[r.strategy].best.id, r.id)
    assert.deepEqual(data[r.strategy].histogram, { [r.locked]: 1 })
  }
  assert.equal(data.all.starts, 5)
  assert.equal(data.all.best.id, rows[1].id)
  const previous = statistics(rows.slice(0, 1))
  assert.deepEqual(previous.wide, data.wide)
  assert.equal(previous.wide_v2.best, null)
  assert.equal(previous.convert.best, null)
  assert.equal(previous.wide_v2_48.best, null)
  assert.equal(previous.wide_v2_48_net.best, null)
})

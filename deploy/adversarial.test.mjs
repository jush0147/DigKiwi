import test from 'node:test'
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, existsSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { observation, binary, player } from './engine.mjs'
import { History } from './protocol.mjs'
import { decode, readSpawn, terminalRows, palette } from './vision.mjs'
import { Pace, reserve } from './safety.mjs'
import { validTransition, victory } from './keyboard.mjs'
import { openLog, closeLog } from './runtime.mjs'
import { randomUUID } from 'node:crypto'
import { fstatSync, writeFileSync } from 'node:fs'
import { spawn, drop, cells, plan, predict } from './physics.mjs'

const fieldLines = readFileSync(new URL('./evidence/field-100l.jsonl', import.meta.url), 'utf8')
  .trim()
  .split(/\r?\n/)
  .map(JSON.parse)
const obs0 = fieldLines.find((e) => e.event === 'request').observation

for (const policy of ['flux', 'wide_v2', 'wide_v2_48', 'wide_v2_48_net', 'wide_v2_48_trial', 'wide_v2_48_luck', 'convert'])
  test(
    'Rust digkiwi-decide ' +
      policy +
      ' directly rejects unknown fields, 6th preview, 21st row, invalid bag and future info',
    () => {
      const payloads = [
        { ...obs0, seed: 'invalid-offline-injection' },
        { ...obs0, rng: 12345 },
        { ...obs0, bag_mask: 127 },
        { ...obs0, next_bag_mask: 127 },
        { ...obs0, deadline: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0] },
        { ...obs0, next: [...obs0.next, 'O'] },
        { ...obs0, rows: [...obs0.rows, 0] },
        { ...obs0, current: obs0.next[0] },
        { ...obs0, hold: 'I', locked: 0 },
        { ...obs0, remaining: 0 },
        { ...obs0, garbage_rows: 10 },
        { ...obs0, rows: obs0.rows.map((r, i) => (i === 0 ? 1023 : r)) },
        { ...obs0, rows: obs0.rows.map((r, i) => (i === 1 ? obs0.rows[0] : r)) },
      ]
      const input = payloads.map((p) => JSON.stringify(p)).join('\n') + '\n'
      const out = spawnSync(binary('decide'), player(policy), { input, encoding: 'utf8' })
      assert.equal(out.status, 0)
      const replies = out.stdout.trim().split(/\r?\n/).map(JSON.parse)
      assert.equal(replies.length, payloads.length)
      for (const [idx, r] of replies.entries()) {
        assert.equal(r.action, 'error', `Payload ${idx} was not rejected: ${JSON.stringify(r)}`)
      }
    },
  )

test('JS observation() neutralizes toJSON/getters and rejects sparse, extra or malformed fields', () => {
  const evilNext = [...obs0.next]
  evilNext.toJSON = () => ['I', 'O', 'T', 'S', 'Z', 'J']
  const evilRows = [...obs0.rows]
  evilRows.toJSON = () => Array(21).fill(0)
  const cleaned = observation({ ...obs0, next: evilNext, rows: evilRows })
  assert.equal(JSON.parse(JSON.stringify(cleaned)).next.length, 5)
  assert.equal(JSON.parse(JSON.stringify(cleaned)).rows.length, 20)

  const sparseNext = Array(5)
  sparseNext[0] = 'I'
  assert.throws(() => observation({ ...obs0, next: sparseNext }))
  const sparseRows = Array(20)
  assert.throws(() => observation({ ...obs0, rows: sparseRows }))

  assert.throws(() => observation({ ...obs0, locked: -1 }))
  assert.throws(() => observation({ ...obs0, remaining: 1.5 }))
  assert.throws(() => observation({ ...obs0, garbage_rows: 0 }))
})

test('vision.mjs rejects mid-game terminal grey pixels, floating garbage and half-opacity garbage', () => {
  const clear = '0,0,0,0'
  const rgb = (p, a = 255) => [...palette[p], a].join(',')
  const makeBoard = () =>
    Array.from({ length: 200 }, (_, i) => {
      const y = 19 - Math.floor(i / 10)
      return obs0.rows[y] & (1 << (i % 10)) ? rgb('G') : clear
    })
  const makePreview = (piece, h) => {
    const px = Array(h * 4).fill(clear)
    if (piece) {
      const pts = cells(spawn([], piece))
      const top = Math.max(...pts.map(([y]) => y))
      for (const [y, x] of pts) px[4 * (1 + top - y) + x - 3] = rgb(piece)
    }
    return px
  }
  const baseRaw = {
    board: makeBoard(),
    hold: makePreview(null, 4),
    next: obs0.next.flatMap((p) => makePreview(p, 3)),
  }
  const p0 = spawn(obs0.rows, obs0.current)
  for (const [y, x] of cells(drop(obs0.rows, p0)))
    baseRaw.board[(19 - y) * 10 + x] = rgb(obs0.current, 128)
  for (const [y, x] of cells(p0)) if (y < 20) baseRaw.board[(19 - y) * 10 + x] = rgb(obs0.current, 255)

  assert.deepEqual(readSpawn(decode(baseRaw, 100)).o, obs0)

  const greyBad = structuredClone(baseRaw)
  greyBad.board[50] = '106,106,106,255'
  assert.throws(() => decode(greyBad, 100), /unsupported pixel/)

  const term = { remaining: 1, caption: '', board: Array(200).fill(clear) }
  term.board[190] = '106,106,106,255'
  assert.equal(terminalRows(term), null)
  assert.equal(terminalRows({ ...term, remaining: 0, caption: 'GO!' }), null)

  const floatG = structuredClone(baseRaw)
  for (let x = 0; x < 9; x++) floatG.board[9 * 10 + x] = rgb('G')
  assert.throws(() => decode(floatG, 100), /floating garbage/)

  const halfG = structuredClone(baseRaw)
  halfG.board[190] = rgb('G', 128)
  assert.throws(() => decode(halfG, 100), /invalid garbage opacity/)
})

test('safety.mjs enforces PPS bounds, concurrent lock and safe release on rollback', () => {
  for (const bad of [0, -1, 0.24, 4.01, NaN, Infinity]) {
    assert.throws(() => new Pace(bad, 0))
  }
  const pace = new Pace(2, 1000)
  assert.throws(() => pace.check(1499), /rate limit/)
  pace.check(1500)

  const dir = mkdtempSync(join(tmpdir(), 'adv-safety-'))
  const t0 = 1_700_000_000_000
  const rel1 = reserve(dir, t0)
  assert.throws(() => reserve(dir, t0 + 100))
  const fd = openLog(dir, randomUUID())
  assert.throws(() => closeLog(fd, rel1, t0 - 1, false), /clock rollback/)
  assert.throws(() => fstatSync(fd), /EBADF/)
  assert.equal(existsSync(join(dir, 'session.lock')), false)
  assert.throws(() => reserve(dir, t0 - 1))
  const rel = reserve(dir, t0 + 1)
  assert.throws(() => rel1(t0 + 10), /already released/)
  assert(existsSync(join(dir, 'session.lock')))
  rel(t0 + 2)

  const dir2 = mkdtempSync(join(tmpdir(), 'adv-safety2-'))
  const rel2 = reserve(dir2, t0)
  rel2(t0 + 5000)
  reserve(dir2, t0 + 5001)(t0 + 5002)
  const rel3 = reserve(dir2, t0 + 86_400_000)
  rel3(t0 + 86_405_000)
  assert.throws(() => reserve(dir2, t0 + 86_400_000), /clock or ledger/)
})

test('independent 7-bag legality across all 195 turns of field-100l.jsonl', () => {
  const reqs = fieldLines.filter((e) => e.event === 'request').map((e) => e.observation)
  const decs = fieldLines.filter((e) => e.event === 'decision').map((e) => e.decision)
  const hist = new History()
  let prev = null
  for (let i = 0; i < reqs.length; i++) {
    hist.accept(reqs[i], prev)
    const landing = plan(reqs[i], decs[i])
    const pred = predict(reqs[i], landing)
    const held = decs[i].inputs[0] === 'Hold'
    const q = !held
      ? { hold: reqs[i].hold, known: reqs[i].next }
      : { hold: reqs[i].current, known: reqs[i].hold ? reqs[i].next : reqs[i].next.slice(1) }
    prev = { ...pred, ...q }
  }
})

test('terminal grey with visible zero must preserve occupancy without fabricating colours', () => {
  const lastReq = fieldLines.filter((e) => e.event === 'request').at(-1).observation
  const lastDec = fieldLines.filter((e) => e.event === 'decision').at(-1).decision
  const pred = predict(lastReq, plan(lastReq, lastDec))
  assert.equal(pred.remaining, 0)
  assert.deepEqual(pred.expected.slice(0, 2), [959, 16])
  const sample = fieldLines.find((e) => e.event === 'last_visible_centres').sample
  assert.deepEqual(terminalRows({ ...sample, remaining: 0 }), pred.expected)
})

test('last HD may hide counter and show a legitimate finish caption in the same sample', () => {
  for (const caption of ['Finished!', 'Complete', 'Congratulations!', 'SUCCESS.']) {
    assert(victory(caption))
    for (const remaining of [1, 0, null]) {
      assert(validTransition({ remaining }, { remaining: null, caption }, true))
      assert(!validTransition({ remaining }, { remaining: null, caption }, false))
    }
  }
  for (const caption of ['GO!', 'Game over', 'Finished! retry', 'Paused']) {
    assert(!validTransition({ remaining: 1 }, { remaining: null, caption }, true))
  }
  assert(!validTransition({ remaining: 2 }, { remaining: null, caption: 'Finished!' }, true))
})
test('live log creates missing directories exclusively and never overwrites a session', () => {
  const dir = join(mkdtempSync(join(tmpdir(), 'log-')), 'fresh', 'local')
  const id = randomUUID(),
    fd = openLog(dir, id)
  closeLog(fd)
  assert(existsSync(join(dir, id + '.jsonl')))
  assert.throws(() => openLog(dir, id), /EEXIST/)
  assert.throws(() => openLog(dir, '../log'))
})
test('a ledger write failure cannot strand a lock or an open log', () => {
  const dir = mkdtempSync(join(tmpdir(), 'io-')),
    fd = openLog(dir, randomUUID())
  const end = reserve(dir, 200)
  writeFileSync(join(dir, 'starts.json.new'), 'collision')
  assert.throws(() => closeLog(fd, end, 202, false), /EEXIST/)
  assert(!existsSync(join(dir, 'session.lock')))
  assert.throws(() => fstatSync(fd), /EBADF/)
})

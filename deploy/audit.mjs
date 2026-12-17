// Standalone reviewer. Intentionally no application, engine or simulator imports.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { join } from 'node:path'

const dir = process.argv[2] ?? join(import.meta.dirname, 'evidence')
const read = (name) => readFileSync(join(dir, name))
const lines = (bytes) =>
  bytes
    .toString()
    .trim()
    .split(/\r?\n/)
    .map((s) => JSON.parse(s))
const report = JSON.parse(read('windows.json'))
const archive = readFileSync(
  new URL('../research/neon_baseline/results/15818451016100473251.jsonl.gz', import.meta.url),
)
assert.equal(createHash('sha256').update(archive).digest('hex'), report.sha256.reference)
const reference = lines(gunzipSync(archive)).slice(1, -1)
assert.equal(reference.length, 159)
for (const name of ['bc4', 'flux', 'kite', 'tilt']) {
  const { n, raw, p50, p95, p99, max, over250 } = report.latency_ms[name]
  assert.equal(n, 159)
  assert(raw.length === n && raw.every((t) => t > 0 && Number.isFinite(t)))
  const sorted = raw.toSorted((a, b) => a - b)
  const q = (p) => sorted[Math.ceil(n * p) - 1]
  assert.deepEqual(
    [p50, p95, p99, max, over250],
    [q(0.5), q(0.95), q(0.99), q(1), raw.filter((t) => t > 250).length],
  )
}
const log = lines(read('flux-2pps.jsonl'))
let index = 0
function take(event) {
  const entry = log[index++]
  assert.equal(entry.event, event)
  assert(entry.ms >= (log[index - 2]?.ms ?? 0))
  return entry
}
const session = take('session')
assert(session.offline && session.strategy === 'flux' && session.pps === 2 && session.bound === null)
assert.equal(session.decide_sha256, report.sha256.decide)
const rules = take('rules')
assert(
  rules.account === 'offline-fixture' &&
    rules.mode === 'cheese100' &&
    rules.ranked === false &&
    rules.hidden === true,
)
const north = {
  I: [
    [-1, 0],
    [0, 0],
    [1, 0],
    [2, 0],
  ],
  O: [
    [0, 0],
    [1, 0],
    [0, 1],
    [1, 1],
  ],
  J: [
    [-1, 1],
    [-1, 0],
    [0, 0],
    [1, 0],
  ],
  L: [
    [-1, 0],
    [0, 0],
    [1, 0],
    [1, 1],
  ],
  T: [
    [-1, 0],
    [0, 0],
    [0, 1],
    [1, 0],
  ],
  S: [
    [-1, 0],
    [0, 0],
    [0, 1],
    [1, 1],
  ],
  Z: [
    [-1, 1],
    [0, 1],
    [0, 0],
    [1, 0],
  ],
}
let last,
  minimum = Infinity,
  keys = 0,
  terminal
for (const r of reference) {
  const actual = take('spawn'),
    input = take('request'),
    decision = take('decision'),
    offer = take('suggestion'),
    ack = take('ack')
  const expected = {
    current: r.cur,
    next: r.q,
    hold: r.hold,
    locked: r.turn,
    remaining: r.remaining,
    garbage_rows: r.g,
    rows: r.rows,
  }
  assert.deepEqual(actual.actual, expected)
  assert.deepEqual(input.observation, expected)
  const d = decision.decision
  assert.equal(d.action, 'play')
  assert.deepEqual(
    [d.piece, d.row, d.column, d.rotation, d.inputs[0] === 'Hold'],
    r.selected.slice(0, 5),
  )
  assert.deepEqual(d.inputs, [...r.path.slice(1, -1).split(', ').filter(Boolean), 'HD'])
  assert.deepEqual(offer.inputs, d.inputs)
  assert.deepEqual(ack.actual_inputs, d.inputs)
  assert.deepEqual(offer.moves, [ack.actual_move])
  assert([decision, offer, ack].every((e) => e.turn === r.turn))
  assert(decision.decision_ms >= 0 && offer.ms - actual.ms >= 499.99)
  if (last !== undefined) minimum = Math.min(minimum, offer.ms - last)
  last = offer.ms
  keys += d.inputs.length
  // Rebuild the four cells solely from the independent TBP centre convention.
  const { x, y, type, orientation } = ack.actual_move.location
  const rot = ['north', 'east', 'south', 'west'].indexOf(orientation)
  assert(rot >= 0 && type === d.piece)
  const points = north[type].map(([dx, dy]) => {
    for (let i = 0; i < rot; i++) [dx, dy] = [dy, -dx]
    return [x + dx, y + dy]
  })
  assert.equal(Math.min(...points.map((p) => p[0])), d.column)
  assert.equal(Math.min(...points.map((p) => p[1])), d.row)
  const after = r.rows.slice()
  for (const [col, row] of points) {
    assert(col >= 0 && col < 10 && row >= 0 && row < 20 && !(after[row] & (1 << col)))
    after[row] |= 1 << col
  }
  const dug = after.slice(0, r.g).filter((m) => m === 1023).length
  const kept = after.filter((m) => m !== 1023)
  const next = reference[r.turn + 1]
  if (next) {
    assert.equal(next.remaining, r.remaining - dug)
    const raised = next.spawned - r.spawned
    assert.equal(next.g, r.g - dug + raised)
    assert.deepEqual(next.rows.slice(raised), kept.concat(Array(20).fill(0)).slice(0, 20 - raised))
  } else {
    assert.equal(r.remaining - dug, 0)
    terminal = kept.concat(Array(20).fill(0)).slice(0, 20)
  }
}
const result = take('result')
assert.deepEqual(result.rows, terminal)
assert(result.locked === 159 && result.status === 'finish' && result.remaining === 0)
assert.equal(take('closed').reason, 'finish')
assert(index === log.length && keys === 729 && minimum >= 500)
// Audit the live run independently. Use the observed changes in garbage
// height to identify new rows. Never generate any holes or unseen draws.
const field = lines(read('field-100l.jsonl'))
const entries = (k) => field.filter((e) => e.event === k)
const frames = entries('request'),
  moves = entries('suggestion'),
  pressed = entries('input')
const acks = entries('ack'),
  locks = entries('lock'),
  answers = entries('decision'),
  starts = entries('spawn')
const meta = field[0]
assert(
  meta.engineering && !meta.offline && meta.pps === 2 && meta.bound === null && meta.strategy === 'flux',
)
assert.equal(meta.decide_sha256, report.sha256.decide)
assert.equal(entries('start').length, 1)
assert.equal(entries('terminal_attempt').length, 1)
assert.equal(field.at(-1).reason, 'changed while sampling')
assert(field.every((e, i) => e.ms >= (field[i - 1]?.ms ?? 0) && !('id' in e) && !('at' in e)))
assert([frames, moves, answers, starts].every((arr) => arr.length === 195))
assert(acks.length === 194 && locks.length === 194 && entries('key_ack').length === 722)
assert.equal(pressed.length, 917)
const sample = entries('last_visible_centres')[0].sample
assert(sample.remaining === null && sample.board.length === 200)
const endMasks = Array(20).fill(0)
sample.board.forEach((c, i) => {
  assert(['0,0,0,0', '106,106,106,255'].includes(c))
  if (c === '106,106,106,255') endMasks[19 - Math.floor(i / 10)] |= 1 << i % 10
})
let lastDrop,
  minDropGap = Infinity,
  seenKeys = 0,
  drawCount = 0,
  bag = new Set(),
  revealed = []
for (const [i, { observation: o }] of frames.entries()) {
  assert.deepEqual(Object.keys(o).sort(), [
    'current',
    'garbage_rows',
    'hold',
    'locked',
    'next',
    'remaining',
    'rows',
  ])
  assert.equal(o.locked, i)
  assert(o.rows.length === 20 && o.next.length === 5 && o.remaining > 0)
  assert.deepEqual(o, starts[i].actual)
  if (i === 0) assert(o.remaining === 100 && o.garbage_rows === 9 && o.hold === null)
  else assert.deepEqual(locks[i - 1].actual, o)
  const queue = [o.current, ...o.next]
  assert.deepEqual(queue.slice(0, revealed.length), revealed)
  for (const piece of queue.slice(revealed.length)) {
    if (drawCount % 7 === 0) bag.clear()
    assert(/^[IJLOSTZ]$/.test(piece) && !bag.has(piece))
    bag.add(piece)
    drawCount++
  }
  assert.equal(drawCount, i + 6 + Number(o.hold !== null))
  for (let y = 0; y < o.garbage_rows; y++) {
    const gap = 1023 ^ o.rows[y]
    assert(gap > 0 && !(gap & (gap - 1)) && o.rows[y] !== o.rows[y - 1])
  }
  const d = answers[i].decision,
    off = moves[i],
    inputs = pressed.filter((e) => e.turn === i)
  assert(answers[i].turn === i && off.turn === i && off.moves.length === 1)
  assert.deepEqual(
    inputs.map((e) => e.key),
    d.inputs,
  )
  assert.deepEqual(off.inputs, d.inputs)
  assert(inputs[0].ms - starts[i].ms >= 500 && inputs.at(-1).key === 'HD')
  assert(
    d.inputs
      .slice(0, -1)
      .every((k) => ['Left', 'Right', 'Hold', 'SD', 'CW', 'CCW', 'Rot180'].includes(k)),
  )
  const hd = inputs.at(-1).ms
  if (i) minDropGap = Math.min(minDropGap, hd - lastDrop)
  lastDrop = hd
  seenKeys += inputs.length
  const swap = d.inputs[0] === 'Hold'
  assert(!d.inputs.slice(1).includes('Hold'))
  revealed = queue.slice(swap && !o.hold ? 2 : 1)
  assert.equal(d.piece, swap ? (o.hold ?? o.next[0]) : o.current)
  const { type, x, y, orientation } = off.moves[0].location
  assert.equal(type, d.piece)
  const r = ['north', 'east', 'south', 'west'].indexOf(orientation)
  assert(r >= 0)
  const rows = o.rows.slice(),
    coordinates = []
  for (let [dx, dy] of north[type]) {
    for (let j = 0; j < r; j++) [dx, dy] = [dy, -dx]
    const col = x + dx,
      row = y + dy
    assert(col >= 0 && col < 10 && row >= 0 && row < 20 && !(rows[row] & (1 << col)))
    rows[row] |= 1 << col
    coordinates.push([row, col])
  }
  assert.equal(Math.min(...coordinates.map((c) => c[0])), d.row)
  assert.equal(Math.min(...coordinates.map((c) => c[1])), d.column)
  const dug = rows.slice(0, o.garbage_rows).filter((m) => m === 1023).length
  const kept = rows.filter((m) => m !== 1023).concat(Array(20).fill(0))
  const next = frames[i + 1]?.observation
  if (next) {
    assert.deepEqual(acks[i].actual_move, off.moves[0])
    assert.deepEqual(acks[i].actual_inputs, d.inputs)
    assert(locks[i].keys === seenKeys && locks[i].locked === i + 1 && locks[i].ms > hd)
    assert.equal(next.hold, swap ? o.current : o.hold)
    assert.equal(next.remaining, o.remaining - dug)
    const added = next.garbage_rows - o.garbage_rows + dug
    assert(added >= 0 && added <= 9)
    assert.deepEqual(next.rows.slice(added), kept.slice(0, 20 - added))
  } else {
    assert.equal(o.remaining - dug, 0)
    assert.deepEqual(kept.slice(0, 20), endMasks)
  }
}
assert(seenKeys === 917 && minDropGap >= 500)
const playback = JSON.parse(read('playback.json'))
assert(playback.player_matches_dedicated_account && playback.frames.length >= 3)
assert.equal(playback.frames[0].remaining, 100)
for (const [i, f] of playback.frames.entries()) {
  if (i) {
    const prior = playback.frames[i - 1]
    assert(f.remaining < prior.remaining && +f.stats['#'] > +prior.stats['#'])
  }
}
const viewed = playback.frames.at(-1)
assert(viewed.control === 'Play' && viewed.remaining === 0 && +viewed.stats['#'] === frames.length)
assert.equal(viewed.stats.Time, '2:43.872')
assert.equal(viewed.stats.PPS, '1.19')
console.log(
  JSON.stringify({
    observedTurns: frames.length,
    liveLockEvents: locks.length,
    finalMaskMatched: true,
    playback: viewed.stats,
    inputs: seenKeys,
    softDrops: pressed.filter((e) => e.key === 'SD').length,
    minimumHdGapMs: +minDropGap.toFixed(3),
  }),
)
// Check the field reports separately. A partial turn never counts as a lock.
const opaque = lines(read('opaque-stop.jsonl'))
assert.equal(opaque.at(-1).reason, 'unsupported pixel 44,88,0,255')
assert(!opaque.some((e) => ['input', 'request', 'lock'].includes(e.event)))
const { board, next, hold } = opaque.at(-2).sample
assert(board.length === 200 && next.length === 60 && hold.length === 16)
assert.deepEqual(
  board.flatMap((v, i) => (v === '44,88,0,255' ? [i] : [])),
  [94, 95, 103, 104],
)
const blank = lines(read('opening-stop.jsonl'))
assert.equal(blank.at(-1).reason, 'opening timeout; no retry')
assert(!blank.some((e) => ['input', 'request', 'lock'].includes(e.event)))
const stopped = lines(read('ground-stop.jsonl'))
const events = (type) => stopped.filter((e) => e.event === type)
assert(stopped.every((e, i) => e.ms >= (stopped[i - 1]?.ms ?? 0) && !('id' in e) && !('at' in e)))
const live = stopped[0]
assert(!live.offline && live.strategy === 'flux' && live.pps === 2 && live.bound === null)
assert.equal(live.decide_sha256, report.sha256.decide)
assert.equal(events('start').length, 1)
assert.equal(events('lock').length, 18)
assert.equal(events('input').length, 85)
assert.equal(events('request').length, 19)
assert(!events('replay').length && !events('game').length)
assert.equal(stopped.at(-1).reason, 'ground contact timeout')
let priorHd = 0,
  hdGap = Infinity,
  count = 0
for (const [turn, { observation: o }] of events('request').entries()) {
  assert.deepEqual(Object.keys(o).sort(), [
    'current',
    'garbage_rows',
    'hold',
    'locked',
    'next',
    'remaining',
    'rows',
  ])
  assert(o.locked === turn && o.next.length === 5 && o.rows.length === 20)
  assert.deepEqual(o, events('spawn')[turn].actual)
  if (turn) assert.deepEqual(o, events('lock')[turn - 1].actual)
  const decision = events('decision')[turn].decision
  const offer = events('suggestion')[turn]
  const keys = events('input').filter((e) => e.turn === turn)
  assert.deepEqual(offer.inputs, decision.inputs)
  assert(keys[0].ms - events('spawn')[turn].ms >= 500)
  if (turn === 18) {
    assert.deepEqual(
      keys.map((e) => e.key),
      ['SD', 'Right', 'Right', 'CCW'],
    )
    assert.deepEqual(
      keys.map((e) => e.key),
      decision.inputs.slice(0, 4),
    )
    assert(stopped.at(-1).ms - events('key_ack').at(-3).ms >= 350)
    break
  }
  const ack = events('ack')[turn],
    lock = events('lock')[turn]
  assert.deepEqual(
    keys.map((e) => e.key),
    decision.inputs,
  )
  assert.deepEqual(ack.actual_inputs, decision.inputs)
  assert.deepEqual([ack.actual_move], offer.moves)
  count += keys.length
  assert(lock.keys === count && lock.locked === turn + 1)
  const hd = keys.at(-1)
  assert(hd.key === 'HD' && hd.ms < lock.ms)
  if (turn) hdGap = Math.min(hdGap, hd.ms - priorHd)
  priorHd = hd.ms
}
assert(hdGap >= 500 && count === 81 && events('lock').at(-1).remaining === 90)
const bench = JSON.parse(read('ground-check.json'))
assert(bench.offline && bench.samples.length === 10)
assert.equal(bench.within350, bench.samples.filter((s) => s.ground_ms < 350).length)
for (const { ground_ms, key_ms } of bench.samples) {
  assert(key_ms.length === 7 && key_ms.every((v) => v > 0))
  assert(Math.abs(ground_ms - key_ms.slice(1, -1).reduce((a, b) => a + b)) < 5)
}
console.log(
  JSON.stringify({
    fieldReport: 'stopped',
    locked: 18,
    cleared: 10,
    completedKeys: count,
    inputEvents: 85,
    minimumHdGapMs: +hdGap.toFixed(3),
    offlineGroundChecks: bench.within350,
  }),
)
console.log(
  JSON.stringify({
    offline: true,
    referenceMatches: 159,
    keys,
    minimumGapMs: +minimum.toFixed(3),
    elapsedMs: result.ms,
    meanPps: +(159000 / result.ms).toFixed(4),
    percentilesVerified: 4,
  }),
)

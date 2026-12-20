// Private local diagnostics. Print counts only. Never start the game or modify a log.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { Desk } from './desk.mjs'
import { logDir } from './runtime.mjs'
import { locate, reroute, transient } from './recovery.mjs'
import { afterHold, plan, move, predict } from './physics.mjs'
import { decode, track } from './vision.mjs'
import assert from 'node:assert/strict'
import { RestartTransition, personalBest, resultTime } from './transition.mjs'
const counts = { missed: 0, latePose: 0, unconfirmedDrop: 0, transientPixels: 0, ground: 0, rotation: 0 }
const desk = new Desk()
for (const row of desk.records().filter((r) => r.status === 'operation')) {
  const events = readFileSync(join(logDir, row.id + '.jsonl'), 'utf8')
    .trim()
    .split(/\r?\n/)
    .map(JSON.parse)
  const last = (k) => events.findLast((e) => e.event === k)
  const raw = last('last_visible_centres')?.sample
  const input = last('input'),
    o = last('request')?.observation,
    d = last('decision')?.decision
  if (!input || !o || !raw || d?.action !== 'play') continue
  const { pose, key } = input,
    target = move(o, pose, key)
  const q = afterHold(o, d.inputs[0] === 'Hold')
  let f
  try {
    f = decode(raw, raw.remaining)
  } catch (e) {
    if (!transient(e)) throw e
    counts.transientPixels++
    continue
  }
  if (row.reason === 'no visual acknowledgement for Left') {
    const actual = locate(f, o, q, pose, target, key)
    assert.deepEqual(actual, pose)
    const dest = plan(o, d),
      route = reroute(o, actual, dest)
    assert.deepEqual(plan(o, { ...d, inputs: route }, actual), dest)
    counts.missed++
  } else if (row.reason === 'late visual acknowledgement') {
    if (key === 'HD') {
      counts.unconfirmedDrop++
      continue
    }
    assert.equal(f.hold, q.hold)
    assert.deepEqual(f.next.slice(0, q.queue.length), q.queue)
    track(f, o.rows, target)
    counts.latePose++
  } else if (
    row.reason === 'ground contact timeout' ||
    row.reason === 'no visual acknowledgement for Rot180'
  ) {
    track(f, o.rows, target)
    counts[key === 'Rot180' ? 'rotation' : 'ground']++
  }
}
let reviewedGreyFinishes = 0
for (const row of desk.history.values()) {
  if (!row.review || row.status !== 'awaiting_replay') continue
  const events = readFileSync(join(logDir, row.id + '.jsonl'), 'utf8')
    .trim()
    .split(/\r?\n/)
    .map(JSON.parse)
  const last = (k) => events.findLast((e) => e.event === k)
  const grey = last('terminal_board')
  if (!grey || grey.counter !== null) continue
  const o = last('request').observation
  const result = predict(o, plan(o, last('decision').decision))
  assert.equal(last('terminal_attempt').remaining, 1)
  assert.equal(result.remaining, 0)
  assert.deepEqual(grey.rows, result.expected)
  assert.equal(result.locked, row.review.locked)
  assert.equal(events.filter((e) => e.event === 'input' && e.key === 'HD').length, result.locked)
  reviewedGreyFinishes++
}
let pbRestarts = 0
for (const row of desk.history.values()) {
  if (row.reason !== 'unexpected overlay before restart') continue
  const read = (r) =>
    readFileSync(join(logDir, r.id + '.jsonl'), 'utf8')
      .trim()
      .split(/\r?\n/)
      .map(JSON.parse)
  const rejected = read(row)
  if (rejected.some((e) => ['restart', 'input', 'opening'].includes(e.event))) continue
  assert(!row.entered)
  for (const prior of desk.history.values()) {
    if (prior.status !== 'finish' || !prior.replay) continue
    const events = read(prior)
    if (
      !events[0].batch ||
      events[0].batch !== rejected[0].batch ||
      events[0].index + 1 !== rejected[0].index
    )
      continue
    const last = (k) => events.findLast((e) => e.event === k)
    const stage = last('result_view')?.stage,
      game = last('game')
    if (!personalBest(stage)) continue
    assert(resultTime(stage, game.elapsed_ms))
    const o = last('request').observation,
      pred = predict(o, plan(o, last('decision').decision))
    assert.equal(pred.locked, game.locked)
    assert.equal(pred.remaining, 0)
    if (last('terminal_board')) assert.deepEqual(pred.expected, last('terminal_board').rows)
    // Only the previous stage text was recorded, not the rejected gCapt.
    // Exercise the worst case of the entire known card occupying the caption.
    const gate = new RestartTransition(game),
      view = { captions: [stage], remaining: null }
    assert.equal(gate.observe(view, 0), 'settling')
    assert.equal(gate.observe(view, 501), 'ready')
    gate.dispatched()
    assert.equal(gate.observe({ remaining: 100, captions: [stage, 'READY'] }, 530), 'countdown')
    assert.equal(gate.observe({ remaining: 100, captions: [] }, 2300), 'opening')
    pbRestarts++
  }
}
console.log({ ...counts, reviewedGreyFinishes, pbRestarts })

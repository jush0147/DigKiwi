import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { engine, observation, strategies } from './engine.mjs'
import { cells, plan, drop, move, spawn, predict } from './physics.mjs'
import { startObservation, tbpMove, rules } from './protocol.mjs'
import { Pace, reserve } from './safety.mjs'
import { fixture } from './fixture.mjs'
import { Session } from './session.mjs'

const { turns, finish } = fixture()
const [first, second] = turns
const fresh = () => structuredClone(first.frame)
test('explicit extra slot binds to prior end, cannot skip cooldown, replay, or authorize a third start', () => {
  const dir = mkdtempSync(join(tmpdir(), 'digkiwi-')),
    t = 200000000
  reserve(dir, t)(t + 1000)
  const grant = { previousStart: t, previousEnd: t + 1000, limit: 1, expires: t + 1200000 }
  const put = (g) => writeFileSync(join(dir, 'one-extra.json'), JSON.stringify(g))
  put(grant)
  assert.throws(() => reserve(dir, t + 600999), /cooldown/)
  put({ ...grant, previousStart: t - 1 })
  assert.throws(() => reserve(dir, t + 601000), /stale/)
  put(grant)
  reserve(dir, t + 601000)(t + 601100)
  put(grant)
  assert.throws(() => reserve(dir, t + 1201100), /one start/)
  assert.equal(JSON.parse(readFileSync(join(dir, 'starts.json'))).starts.length, 2)
})
test('separate one-shot engineering grant binds both starts, settings and expiry, never a fourth entry', () => {
  const dir = mkdtempSync(join(tmpdir(), 'digkiwi-')),
    t = 200000000
  const starts = [t, t + 601000],
    end = t + 602000
  writeFileSync(join(dir, 'starts.json'), JSON.stringify({ starts, end }))
  const grant = {
    previousStarts: starts,
    previousStart: starts[1],
    previousEnd: end,
    limit: 1,
    expires: end + 120000,
  }
  const put = (g) => writeFileSync(join(dir, 'one-debug.json'), JSON.stringify(g))
  const cfg = { strategy: 'flux', pps: 2, bound: null }
  assert.throws(() => reserve(dir, end + 60000, cfg), /cooldown/)
  put(grant)
  assert.throws(() => reserve(dir, end + 59999, cfg), /cooldown/)
  assert.throws(() => reserve(dir, end + 120000, cfg), /stale/)
  for (const changes of [{ pps: 4 }, { bound: 161 }, { strategy: 'tilt' }])
    assert.throws(() => reserve(dir, end + 60000, { ...cfg, ...changes }), /configuration/)
  put({ ...grant, previousStarts: [t - 1, starts[1]] })
  assert.throws(() => reserve(dir, end + 60000, cfg), /wrong previous/)
  put(grant)
  reserve(dir, end + 60000, cfg)(end + 61000)
  put(grant)
  assert.throws(() => reserve(dir, end + 700000, cfg), /one start/)
  assert.equal(JSON.parse(readFileSync(join(dir, 'starts.json'))).starts.length, 3)
})
function fake(bot = { decide: async () => first.decision, stop() {} }, opts = {}) {
  let ms = 0
  const events = []
  const session = new Session(bot, {
    clock: { now: () => ms },
    wait: async (n) => {
      ms += n
    },
    log: (event, data) => events.push({ event, ms, ...data }),
    ...opts,
  })
  return {
    session,
    events,
    send: (m) => session.receive(m),
    advance: (n) => {
      ms += n
    },
  }
}
async function ready(bot, options) {
  const h = fake(bot, options)
  assert.deepEqual(await h.send(rules), { type: 'ready' })
  return h
}
async function suggest(h, frame = first.frame) {
  await h.send(frame)
  return h.send({ type: 'suggest', turn: frame.turn })
}
const play = (reply) => ({ type: 'play', turn: reply.turn, move: reply.moves[0], inputs: reply.inputs })

test('all 159 observations and 729 inputs through the real persistent decision executable', async () => {
  const h = await ready(engine('flux'), { pps: 4 })
  let keys = 0
  try {
    for (const turn of turns) {
      const reply = await suggest(h, turn.frame)
      assert.deepEqual(reply.inputs, turn.decision.inputs)
      keys += reply.inputs.length
      await h.send(play(reply))
    }
    const result = await h.send(finish)
    assert.equal(result.locked, 159)
    assert.equal(result.remaining, 0)
    assert.equal(keys, 729)
    assert(h.session.done)
    assert.deepEqual(
      h.events.filter((e) => e.event === 'request').map((e) => e.observation),
      turns.map((t) => t.observation),
    )
    const times = h.events.filter((e) => e.event === 'suggestion').map((e) => e.ms)
    times.forEach((t, i) => assert(t - (times[i - 1] ?? 0) >= 250))
    await assert.rejects(h.send(rules))
  } finally {
    h.session.close()
  }
})
for (const name of strategies)
  test(name + ' real process opening and path validation', async () => {
    const h = await ready(engine(name))
    try {
      const r = await suggest(h)
      assert.equal(r.moves.length, 1)
      assert.equal(r.inputs.at(-1), 'HD')
    } finally {
      h.session.close()
    }
  })
test('real Bound and no auto-restart', async () => {
  const h = await ready(engine('flux', 1), { bound: 1 })
  try {
    const r = await suggest(h)
    assert.equal(r.reason, 'bound')
    assert.deepEqual(r.moves, [])
    await assert.rejects(h.send(first.frame))
  } finally {
    h.session.close()
  }
})
test('no network, browser, hidden queue or simulator imported by the decision path', () => {
  for (const name of ['adapter', 'engine', 'physics', 'protocol', 'safety', 'session']) {
    const src = readFileSync(new URL('./' + name + '.mjs', import.meta.url), 'utf8')
    assert.doesNotMatch(
      src,
      /from ['"].*fixture|playwright|WebSocket|fetch\(|node:(net|https?|tls|dgram)|binary\('play'\)/,
    )
  }
})
test('no extras at either boundary, including arrays with a serializer', async () => {
  for (const extra of [
    'seed',
    'rng',
    'bag_state',
    'deadline',
    'hidden',
    'garbage_preview',
    'randomizer',
  ]) {
    assert.throws(() => observation({ ...first.observation, [extra]: 1 }))
    const h = await ready()
    await assert.rejects(h.send({ ...fresh(), [extra]: 'MUST-NOT-LOG' }))
    assert(!JSON.stringify(h.events).includes('MUST-NOT-LOG'))
    assert(h.session.done)
  }
  const next = first.observation.next.slice()
  next.toJSON = () => ['T', 'O', 'Z', 'J', 'S', 'I']
  assert.deepEqual(
    JSON.parse(JSON.stringify(observation({ ...first.observation, next }))),
    first.observation,
  )
  const f = fresh()
  // A seventh element must be rejected by length without inspecting it.
  Object.defineProperty(f.queue, 6, {
    get() {
      throw Error('forbidden read')
    },
  })
  assert.throws(() => startObservation(f), /current \+ five/)
})
test('reject wrong account, ranking, mode, missing approval metadata or unextended TBP', async () => {
  for (const msg of [
    { type: 'rules' },
    { ...rules, account: 'Other' },
    { ...rules, hidden: false },
    { ...rules, ranked: true },
    { ...rules, mode: 'multiplayer' },
    { ...rules, profile: 'tbp' },
  ]) {
    const h = fake()
    await assert.rejects(h.send(msg))
    assert(h.session.done)
  }
})
test('reject malformed or inconsistent opening before touching the engine', async () => {
  for (const change of [
    (m) => m.board.push(Array(10).fill(null)),
    (m) => m.board[0].pop(),
    (m) => m.board[0].fill('G'),
    (m) => (m.board[19][4] = 'J'),
    (m) => (m.board[5] = m.board[4]),
    (m) => m.queue.pop(),
    (m) => (m.queue[2] = m.queue[0]),
    (m) => (m.queue[3] = '?'),
    (m) => (m.hold = 'S'),
    (m) => m.turn++,
    (m) => m.remaining--,
    (m) => (m.queue = ['Z', 'S', 'L', 'O', 'T', 'I']),
  ]) {
    const h = await ready(),
      m = fresh()
    change(m)
    await assert.rejects(h.send(m))
    assert(h.session.done && !h.events.some((e) => e.event === 'request'))
  }
})
test('refuse stale or unverified execution, duplicate request and unsolicited draws', async () => {
  for (const change of [
    (m) => m.turn++,
    (m) => m.move.location.y++,
    (m) => m.inputs.pop(),
    (m) => (m.type = 'suggest'),
    (m) => (m.type = 'new_piece'),
    (m) => (m.extra = 'untrusted'),
  ]) {
    const h = await ready()
    const m = play(await suggest(h))
    change(m)
    await assert.rejects(h.send(m))
    assert(h.session.done)
  }
})
test('post-lock: shifted hold, queue, bag, board, line count or lock index must stop', async () => {
  for (const change of [
    (m) => m.turn++,
    (m) => m.remaining++,
    (m) => (m.hold = null),
    (m) => (m.queue[1] = 'I'),
    (m) => (m.queue[4] = 'T'),
    (m) => (m.board[10][1] = 'T'),
    (m) => (m.board[0] = m.board[3]),
  ]) {
    const h = await ready()
    await h.send(play(await suggest(h)))
    const m = structuredClone(second.frame)
    change(m)
    await assert.rejects(h.send(m))
    assert(h.session.done)
    assert.equal(h.events.filter((e) => e.event === 'request').length, 1)
  }
})
test('unseen refill allowed only at the predicted floor, never above it', async () => {
  const h = await ready({ decide: async (o) => turns[o.locked].decision, stop() {} })
  for (const { frame, observation: o, decision: d } of turns) {
    await h.send(play(await suggest(h, frame)))
    const pred = predict(o, plan(o, d))
    if (pred.refill > 0) {
      const bad = structuredClone(turns[frame.turn + 1].frame)
      bad.board[pred.refill + 1][0] = 'L'
      await assert.rejects(h.send(bad))
      assert(h.session.done)
      return
    }
  }
  assert.fail('fixture did not exercise refill')
})
test('wrong landing, multiple drops, injected controls and no_move produce no suggestion', async () => {
  for (const d of [
    { action: 'no_move' },
    { action: 'error' },
    { action: 'stop', upper: 0 },
    { ...first.decision, row: 11 },
    { ...first.decision, inputs: ['Hold', 'Hold', 'HD'] },
    { ...first.decision, inputs: ['F4', 'HD'] },
    { ...first.decision, inputs: ['HD', 'HD'] },
  ]) {
    const h = await ready({ decide: async () => d, stop() {} })
    await assert.rejects(suggest(h))
    assert(h.session.done && !h.events.some((e) => e.event === 'suggestion'))
  }
})
test('stop during in-flight search discards even a later valid reply', async () => {
  let complete
  const h = await ready({
    decide: () =>
      new Promise((r) => {
        complete = r
      }),
    stop() {},
  })
  await h.send(first.frame)
  const search = h.send({ type: 'suggest', turn: 0 })
  await h.send({ type: 'stop' })
  complete(first.decision)
  await assert.rejects(search)
  assert(!h.events.some((e) => e.event === 'suggestion'))
})
test('pacing stalls cannot be banked, limits persist and concurrent launches fail', () => {
  const dir = mkdtempSync(join(tmpdir(), 'digkiwi-')),
    t = 200000000
  const finish = reserve(dir, t)
  assert.throws(() => reserve(dir, t + 1))
  finish(t + 500)
  assert.throws(() => reserve(dir, t + 1000), /cooldown/)
  assert.throws(() => reserve(dir, t + 600501), /one start/)
  reserve(dir, t + 86400000)(t + 86400001)
  for (const n of [0, NaN, Infinity, 4.001, -1]) assert.throws(() => new Pace(n, 0))
  const pace = new Pace(2, 0)
  assert.throws(() => pace.check(499))
  pace.check(2000)
  pace.confirm(2001)
  assert.equal(pace.wait(2050), 451)
})
test('all 28 orientations map to the same four cells using TBP true centres', () => {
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
  for (const piece of Object.keys(north))
    for (let r = 0; r < 4; r++) {
      const p = { piece, r, x: 3, y: 7 }
      const {
        location: { x, y, orientation },
      } = tbpMove(p)
      const n = ['north', 'east', 'south', 'west'].indexOf(orientation)
      const decoded = north[piece].map(([dx, dy]) => {
        for (let i = 0; i < n; i++) [dx, dy] = [dy, -dx]
        return [y + dy, x + dx]
      })
      assert.deepEqual(decoded.sort(), cells(p).sort())
    }
})
test('revalidate a gravity-shifted path, explicit sonic drop and a stale decision', () => {
  const o = first.observation,
    p = spawn(o.rows, o.current)
  assert.deepEqual(move(o, p, 'SD'), drop(o.rows, p))
  assert.deepEqual(plan(o, first.decision, { ...p, y: p.y - 3 }), plan(o, first.decision))
  const t = turns.find((t) => !t.decision.inputs.includes('Hold'))
  const active = spawn(t.observation.rows, t.observation.current)
  assert.throws(() => plan(t.observation, t.decision, { ...active, x: active.x + 1 }))
})

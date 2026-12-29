import test from 'node:test'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { binary, engine, observation } from './engine.mjs'
import { cells, move, plan, spawn, drop, predict, afterHold } from './physics.mjs'
import { decode, palette, readSpawn, track, terminalRows } from './vision.mjs'
import { airborne, race } from './controller.mjs'

test('split board and preview renders after Hold or HD get one guarded reread without a second key', async () => {
  for (const key of ['Hold', 'HD'])
    for (const persistent of [true, false]) {
      const io = fixture(),
        send = io.send,
        read = io.read
      let stale
      io.recover = true
      io.send = async (...args) => {
        const actual = await send(...args)
        if (args[0] !== key) return actual
        stale = args[1]
        return stale
      }
      io.read = async () => (persistent && stale ? stale : read())
      const game = race(
        io,
        { decide: async (o) => (o.locked ? { action: 'stop', upper: 0 } : first), stop() {} },
        draw(opening),
        { pps: 4, bound: 175 },
      )
      if (persistent)
        await assert.rejects(
          game,
          /Hold mismatch|post-lock queue|line counter|garbage count|unexpected active/,
        )
      else assert.equal((await game).locked, 1)
      assert.equal(io.events.filter((e) => e.type === 'input' && e.key === key).length, 1)
      assert.equal(io.events.filter((e) => e.type === 'resample').length, 1)
    }
})
const turns = execFileSync(
  binary('play'),
  ['--strategy', 'flux', '--uniform', '--seed', '15818451016100473251', '--trace'],
  { encoding: 'utf8', windowsHide: true },
)
  .trim()
  .split('\n')
  .map((x) => JSON.parse(x))
assert.equal(turns.pop().pieces, 159)
const { observation: opening, decision: first } = turns[0]
const clear = '0,0,0,0'
test('actual directly sampled S opening, opaque shadow, no tolerance for a shifted or false projection', async () => {
  const log = readFileSync(new URL('./evidence/opaque-stop.jsonl', import.meta.url), 'utf8')
    .trim()
    .split('\n')
    .map(JSON.parse)
  const { sample } = log.at(-2)
  const { o } = readSpawn(decode(sample, sample.remaining))
  assert.equal(o.current, 'S')
  assert.equal(o.hold, null)
  assert.equal(o.garbage_rows, 9)
  assert.deepEqual(o.next, ['I', 'J', 'Z', 'T', 'O'])
  assert.deepEqual(o.rows.slice(0, 9), [1015, 767, 1022, 1019, 991, 895, 1007, 1021, 1019])
  const bot = engine('flux')
  try {
    const d = await bot.decide(o)
    assert.equal(d.action, 'play')
    plan(o, d)
  } finally {
    bot.stop()
  }
  for (const v of ['44,80,0,255', '44,88,0,128', '76,76,76,255', '107,7,27,255', clear]) {
    const bad = structuredClone(sample)
    bad.board[94] = v
    assert.throws(() => readSpawn(decode(bad, 100)))
  }
  const shifted = structuredClone(sample)
  shifted.board[94] = clear
  shifted.board[93] = '44,88,0,255'
  assert.throws(() => readSpawn(decode(shifted, 100)))
  const bad = structuredClone(sample)
  bad.next[4] = '44,88,0,255'
  assert.throws(() => decode(bad, 100))
})
test('all seven opaque shadow palettes agree with translucent ghosts and are excluded from settled rows', () => {
  for (const k of 'IJLOSTZ') {
    const o = { ...opening, current: k }
    const pose = spawn(o.rows, k)
    const frame = draw(o, pose)
    const board = frame.grid
      .toReversed()
      .join('')
      .split('')
      .map((c) =>
        c === '.'
          ? clear
          : c === k.toLowerCase()
            ? [...palette[k].map((v) => Math.floor(v / 2)), 255].join(',')
            : rgb(c),
      )
    const actual = decode(
      { board, hold: preview(null, 4), next: o.next.flatMap((p) => preview(p, 3)) },
      100,
    )
    assert.deepEqual(actual, frame)
    assert.deepEqual(readSpawn(actual).o, o)
  }
})
const rgb = (p, a = 255) => [...palette[p], a].join(',')
function preview(piece, height) {
  const pixels = Array(height * 4).fill(clear)
  if (piece) {
    const points = cells(spawn([], piece))
    const top = Math.max(...points.map(([i]) => i))
    for (const [y, x] of points) pixels[4 * (1 + top - y) + x - 3] = rgb(piece)
  }
  return pixels
}
function draw(o, p = spawn(o.rows, o.current), hold = o.hold, next = o.next) {
  const board = Array.from({ length: 200 }, (_, i) => {
    const y = 19 - Math.floor(i / 10)
    return o.rows[y] & (1 << i % 10) ? rgb(y < o.garbage_rows ? 'G' : 'T') : clear
  })
  for (const [y, x] of cells(drop(o.rows, p))) board[(19 - y) * 10 + x] = rgb(p.piece, 128)
  for (const [y, x] of cells(p)) if (y < 20) board[(19 - y) * 10 + x] = rgb(p.piece)
  return decode({ board, hold: preview(hold, 4), next: next.flatMap((v) => preview(v, 3)) }, o.remaining)
}
function fixture(fault = '', trace = turns) {
  let current = draw(trace[0].observation)
  let time = 0,
    i = 0,
    q = trace[0].observation.next,
    held = false
  const log = []
  return {
    now: () => time,
    sleep: async (ms) => {
      time += ms
    },
    guard: async () => {
      if (fault === 'blur') throw Error('blur')
    },
    read: async () => current,
    send: async (key, before, pose, target, rows, last) => {
      const o = trace[i].observation
      time += fault === 'ground' && i === 18 ? (key === 'CCW' ? 300 : 80) : 17
      if (fault === 'miss') return before
      if (key === 'HD') {
        i++
        if (last) return fault?.ending ?? { remaining: 0 }
        const next = trace[i].observation
        q = next.next
        held = false
        const f = (current = draw(next))
        if (fault === 'garbage') f.rows[4] ^= 8
        if (fault === 'counter') f.remaining++
        if (fault === 'queue') f.next[0] = 'I'
        if (fault === 'hold') f.hold = null
        return f
      }
      if (key === 'Hold') {
        held = true
        if (!o.hold) q = [...q.slice(1), trace[i + 1].observation.next[3]]
      }
      return (current = draw(o, target, held ? o.current : o.hold, q))
    },
    log: (type, event) => log.push({ type, ...event }),
    events: log,
  }
}
test('195 real observations reproduce in Flux. Confirm terminal mask without fabricating a visible counter', async () => {
  const log = readFileSync(new URL('./evidence/field-100l.jsonl', import.meta.url), 'utf8')
    .trim()
    .split('\n')
    .map(JSON.parse)
  const trace = log.filter((e) => e.event === 'request')
  assert.equal(trace.length, 195)
  const { sample } = log.find((e) => e.event === 'last_visible_centres')
  assert.equal(sample.remaining, null)
  const rows = terminalRows(sample)
  assert.deepEqual(rows, [959, 16, ...Array(18).fill(0)])
  assert.throws(() => decode(sample, 1), /unsupported pixel/)
  assert.equal(terminalRows({ ...sample, remaining: 1 }), null)
  const bad = structuredClone(sample)
  bad.board[0] = '99,99,99,255'
  assert.throws(() => terminalRows(bad), /mixed/)
  const io = fixture({ ending: { remaining: null, greyRows: rows } }, trace),
    bot = engine('flux')
  try {
    const result = await race(io, bot, draw(trace[0].observation), { pps: 2 })
    assert.equal(result.status, 'awaiting_replay')
    assert.equal(result.keys, 917)
    assert.deepEqual(
      io.events.filter((e) => e.type === 'decision').map((e) => e.decision),
      log.filter((e) => e.event === 'decision').map((e) => e.decision),
    )
    assert.equal(io.events.filter((e) => e.type === 'lock').length, 194)
    assert.equal(io.events.filter((e) => e.type === 'terminal_board').length, 1)
  } finally {
    bot.stop()
  }
  const wrong = rows.slice()
  wrong[1] ^= 1
  const replay = {
    decide: async (o) => log.filter((e) => e.event === 'decision')[o.locked].decision,
    stop() {},
  }
  const zero = fixture({ ending: { remaining: 0, greyRows: rows } }, trace)
  const completed = await race(zero, replay, draw(trace[0].observation), { pps: 2 })
  assert.equal(completed.status, 'finish')
  assert.equal(completed.locked, 195)
  const final = zero.events.find((e) => e.status === 'finish')
  assert.deepEqual(final.rows, rows)
  assert.equal(zero.events.at(-1).reason, 'finish')
  await assert.rejects(
    race(
      fixture({ ending: { remaining: 0, greyRows: wrong } }, trace),
      replay,
      draw(trace[0].observation),
      { pps: 2 },
    ),
    /grey terminal board mismatch/,
  )
  await assert.rejects(
    race(
      fixture({ ending: { remaining: null, greyRows: wrong } }, trace),
      replay,
      draw(trace[0].observation),
      { pps: 2 },
    ),
    /grey terminal board mismatch/,
  )
})
test('replay the stopped live prefix offline, including the final confirmed CCW and the deadline', async () => {
  const log = readFileSync(new URL('./evidence/ground-stop.jsonl', import.meta.url), 'utf8')
    .trim()
    .split('\n')
    .map(JSON.parse)
  const trace = log.filter((e) => e.event === 'request')
  const decisions = log.filter((e) => e.event === 'decision').map((e) => e.decision)
  const actualKeys = log.filter((e) => e.event === 'input')
  assert.equal(trace.length, 19)
  assert.equal(actualKeys.length, 85)
  const io = fixture('ground', trace),
    bot = engine('flux')
  try {
    await assert.rejects(race(io, bot, draw(trace[0].observation), { pps: 2 }), /ground contact timeout/)
    assert.deepEqual(
      io.events.filter((e) => e.type === 'decision').map((e) => e.decision),
      decisions,
    )
    assert.deepEqual(
      io.events.filter((e) => e.type === 'input').map((e) => e.key),
      actualKeys.map((e) => e.key),
    )
    assert.equal(io.events.filter((e) => e.type === 'lock').length, 18)
    const { sample } = log.at(-2),
      last = actualKeys.at(-1),
      o = trace.at(-1).observation
    const target = move(o, last.pose, last.key)
    assert.deepEqual(track(decode(sample, sample.remaining), o.rows, target), target)
  } finally {
    bot.stop()
  }
})
test('complete rendered 159-piece trace via real JSON Lines process, all 729 inputs and pacing', async () => {
  const io = fixture(),
    bot = engine('flux')
  try {
    const result = await race(io, bot, draw(opening), { pps: 4 })
    assert.equal(result.status, 'finish')
    assert.equal(result.locked, 159)
    assert.equal(result.keys, 729)
    assert.deepEqual(
      io.events.filter((e) => e.type === 'request').map((e) => e.observation),
      turns.map((t) => t.observation),
    )
    const hd = io.events.filter((e) => e.key === 'HD')
    assert.equal(hd.length, 159)
    hd.forEach((e, i) => assert(e.at - (hd[i - 1]?.at ?? 0) >= 250))
  } finally {
    bot.stop()
  }
})
test('missed floor rotations after instant drop are rerouted through a full recorded Flux game', async () => {
  const io = fixture(),
    send = io.send
  io.recover = true
  const missed = new Set()
  io.send = async (...args) => {
    const { turn, key } = io.events.at(-1)
    const inputs = turns[turn].decision.inputs
    if (
      ['CW', 'CCW'].includes(key) &&
      inputs.includes('SD') &&
      io.events.filter((e) => e.type === 'input' && e.turn === turn).at(-2)?.key === 'SD' &&
      !missed.has(turn)
    ) {
      missed.add(turn)
      await io.sleep(85)
      throw Error('no visual acknowledgement for ' + key)
    }
    return send(...args)
  }
  const result = await race(
    io,
    {
      decide: async (o) => structuredClone(turns[o.locked].decision),
      stop() {},
    },
    draw(opening),
    { pps: 4 },
  )
  assert.deepEqual([...missed], [14, 25, 76, 147, 158])
  assert.equal(result.locked, 159)
  assert.equal(result.status, 'finish')
  assert.equal(io.events.filter((e) => e.type === 'recovery').length, 5)
  assert.deepEqual(
    io.events.filter((e) => e.type === 'request').map((e) => e.observation),
    turns.map((t) => t.observation),
  )
  assert.equal(io.events.filter((e) => e.type === 'input' && e.key === 'HD').length, 159)
})
test('allow-list rejects other fields, malformed masks, bag symbols and extra previews', () => {
  for (const other of [
    { seed: '123' },
    { rng: {} },
    { deadline: [] },
    { futureHoles: [] },
    { secret: false },
    { next: [...opening.next, 'O'] },
    { rows: opening.rows.concat(0) },
    { current: 'XX' },
    { rows: Array(20).fill(1023) },
  ])
    assert.throws(() => observation({ ...opening, ...other }))
  const next = opening.next.slice()
  next.toJSON = () => ['I', 'S', 'L', 'O', 'Z', 'T']
  assert.deepEqual(JSON.parse(JSON.stringify(observation({ ...opening, next }))), opening)
})
test('invalid actions and uncertified stops never send a key', async () => {
  for (const d of [
    { action: 'no_move' },
    { action: 'error' },
    { action: 'stop', upper: 0 },
    { ...first, inputs: ['HD', 'HD'] },
    { ...first, inputs: ['Hold', 'Hold', 'HD'] },
    { ...first, inputs: ['F4', 'HD'] },
    { ...first, row: 11 },
  ]) {
    const io = fixture()
    await assert.rejects(race(io, { decide: async () => d, stop() {} }, draw(opening), { pps: 2 }))
    assert(!io.events.some((e) => e.type === 'input'))
  }
})
test('the engine leaves a real 195-lock game early, keeps a real 159-lock game, and needs the option', async () => {
  const log = readFileSync(new URL('./evidence/field-100l.jsonl', import.meta.url), 'utf8')
    .trim().split('\n').map(JSON.parse)
  const slow = log.filter((e) => e.event === 'request').map((e) => ({ observation: e.observation }))
  const moves = log.filter((e) => e.event === 'decision').map((e) => e.decision)
  const bot = engine('wide_v2_48_net', 161, { pps: 4, every: 10 })
  try {
    for (const i of [32, 60, 100, 140]) assert.equal((await bot.decide(turns[i].observation)).action, 'play')
    // Its own moves until the engine would leave.
    const asked = [], io = fixture('', slow)
    const decide = async (o) => {
      asked.push(o.locked)
      const d = o.locked < 28 ? null : await bot.decide(o)
      return d?.action === 'leave' ? d : moves[o.locked]
    }
    const result = await race(io, { decide, stop() {} }, draw(slow[0].observation), { pps: 4, bound: 161, giveUp: true })
    assert.equal(result.status, 'bound')
    assert(result.locked >= 32 && result.locked < 90 && result.leave.expected > result.leave.most)
    assert.equal(result.upper, undefined)
    // The player is not asked again, and no key follows the last confirmed lock.
    assert.equal(asked.length, result.locked + 1)
    assert.deepEqual(io.events.findLast((e) => e.type === 'decision').decision, { action: 'leave', ...result.leave })
    assert(io.events.findLastIndex((e) => e.type === 'input') < io.events.findLastIndex((e) => e.type === 'request'))
    const early = fixture('', slow)
    await assert.rejects(
      race(early, { decide: async () => ({ action: 'leave', ...result.leave }), stop() {} }, draw(slow[0].observation), {
        pps: 4,
        bound: 161,
      }),
      /invalid leave/,
    )
    assert(!early.events.some((e) => e.type === 'input'))
  } finally {
    bot.stop()
  }
})
test('Bound via native process, no restart', async () => {
  const bot = engine('flux', 1),
    io = fixture()
  try {
    const result = await race(io, bot, draw(opening), { pps: 2, bound: 1 })
    assert.equal(result.status, 'bound')
    assert(!io.events.some((e) => e.type === 'input'))
  } finally {
    bot.stop()
  }
})
test('visible missed shift and transient pixels are re-observed, keeping the original landing', async () => {
  for (const reason of ['no visual acknowledgement for Left', 'unsupported pixel 172,12,44,255']) {
    const io = fixture(),
      send = io.send
    let fault = true
    io.recover = true
    io.send = async (...args) => {
      if (fault && args[0] === 'Left') {
        fault = false
        if (reason.startsWith('unsupported')) await send(...args)
        throw Error(reason)
      }
      return send(...args)
    }
    const bot = { decide: async (o) => (o.locked ? { action: 'stop', upper: 0 } : first), stop() {} }
    const result = await race(io, bot, draw(opening), { pps: 4, bound: 175 })
    assert.equal(result.locked, 1)
    assert.equal(io.events.filter((e) => e.type === 'recovery').length, 1)
    assert.deepEqual(io.events.find((e) => e.type === 'lock').actual, turns[1].observation)
    assert.equal(io.events.filter((e) => e.key === 'HD').length, 1)
  }
})
test('late HD and Hold use a fresh confirmed frame, never a duplicate key', async () => {
  for (const key of ['HD', 'Hold']) {
    const io = fixture(),
      send = io.send
    io.recover = true
    io.send = async (...args) => {
      const frame = await send(...args)
      if (args[0] === key) throw Error('late visual acknowledgement')
      return frame
    }
    const result = await race(
      io,
      { decide: async (o) => (o.locked ? { action: 'stop', upper: 0 } : first), stop() {} },
      draw(opening),
      { pps: 4, bound: 175 },
    )
    assert.equal(result.locked, 1)
    assert.equal(io.events.filter((e) => e.type === 'input' && e.key === key).length, 1)
  }
})
test('recovery cannot change Hold, accept a corrupted board, retry forever or swallow focus loss', async () => {
  for (const kind of ['hold', 'board', 'repeat', 'focus']) {
    const io = fixture(),
      send = io.send,
      read = io.read
    io.recover = true
    let lost = false
    io.send = async (...args) => {
      if (args[0] !== 'Left') return send(...args)
      lost = true
      throw Error('no visual acknowledgement for Left')
    }
    io.read = async () => {
      const f = structuredClone(await read())
      if (lost && kind === 'hold') f.hold = 'L'
      if (lost && kind === 'board') f.rows[2] ^= 4
      if (lost && kind === 'focus') throw Error('lost game focus')
      return f
    }
    await assert.rejects(
      race(io, { decide: async () => first, stop() {} }, draw(opening), { pps: 4 }),
      /unconfirmed position|no safe route|lost game focus/,
    )
    assert(io.events.filter((e) => e.type === 'recovery').length <= 2)
    assert(!io.events.some((e) => e.key === 'HD'))
  }
})
test('a Bound decision on a changed preview cannot authorize another attempt', async () => {
  const io = fixture()
  io.read = async () => ({ ...draw(opening), next: [] })
  await assert.rejects(
    race(io, engine('flux', 1), draw(opening), { pps: 4, bound: 1 }),
    /Bound queue changed/,
  )
  assert(!io.events.some((e) => e.type === 'input'))
})
for (const fault of ['blur', 'miss', 'counter', 'garbage', 'queue', 'hold']) {
  test('stop immediately on ' + fault, async () => {
    const io = fixture(fault)
    await assert.rejects(race(io, { decide: async () => first, stop() {} }, draw(opening), { pps: 2 }))
    assert.equal(io.events.filter((e) => e.type === 'request').length, 1)
    assert.equal(
      io.events.filter((e) => e.type === 'input').length,
      fault === 'blur' ? 0 : fault === 'miss' ? 1 : first.inputs.length,
    )
  })
}
test('gravity may move down, never sideways. Recheck landing, include sonic drop', () => {
  const p = spawn(opening.rows, 'T')
  const lower = { ...p, y: p.y - 3 }
  assert.deepEqual(track(draw(opening, lower), opening.rows, p), lower)
  assert.throws(() => track(draw(opening, { ...p, x: p.x + 1 }), opening.rows, p))
  assert.throws(() => track(draw(opening, p), opening.rows, lower))
  assert.deepEqual(move(opening, p, 'SD'), drop(opening.rows, p))
  assert.deepEqual(plan(opening, first, lower), plan(opening, first))
})
test('unknown colours, bad geometry and tampered garbage fail closed', () => {
  const empty = {
    board: Array(200).fill(clear),
    next: opening.next.flatMap((p) => preview(p, 3)),
    hold: preview(null, 4),
  }
  assert.throws(() => decode({ ...empty, next: [...empty.next, clear] }, 100))
  empty.board[0] = '110,33,22,255'
  assert.throws(() => decode(empty, 100))
  const f = draw(opening)
  f.grid[0] = 'GGGGGGGGGG'
  assert.throws(() => readSpawn(f))
})
test('coarse Windows timers and the key press itself no longer add to every hard drop interval', async () => {
  const run = async (precise) => {
    const io = fixture(),
      { now, send, sleep } = io
    let pressed
    io.sleep = (ms) => sleep(Math.ceil((now() + ms) / 15.625) * 15.625 - now())
    // The key is down five milliseconds after the send, well before its new frame is seen.
    io.send = async (key, ...args) => {
      const at = now()
      const frame = await send(key, ...args)
      if (key === 'HD') pressed = at + 5
      return frame
    }
    io.lastDrop = () => pressed
    if (precise) io.tick = () => sleep(0.05)
    const replay = { decide: async (o) => turns[o.locked].decision, stop() {} }
    assert.equal((await race(io, replay, draw(opening), { pps: 4 })).status, 'finish')
    const hd = io.events.filter((e) => e.key === 'HD').map((e) => e.at)
    const gaps = hd.slice(1).map((at, i) => at - hd[i])
    assert(Math.min(...gaps) >= 250)
    return gaps.reduce((a, b) => a + b) / gaps.length
  }
  assert((await run(true)) < 251)
  assert((await run(false)) > 255)
})
// The same page as `fixture`, which also takes several moves at once. `lose` names a key that never arrives.
function bursting(lose = () => false, spoil = (f) => f) {
  const io = fixture(),
    { send, read, sleep } = io
  let shown = null,
    pose
  io.recover = true
  io.tick = () => sleep(0.05)
  io.bursts = 0
  io.read = async () => shown ?? read()
  io.send = async (...args) => {
    shown = null
    return send(...args)
  }
  io.pauses = []
  io.burst = async (list, seen, deadline, tell, pause) => {
    io.bursts++
    io.pauses.push(pause)
    const began = io.now()
    for (const [n, key] of list.entries()) {
      while (io.now() < began + n * pause) await io.tick()
      tell(n)
      const { turn, pose: from } = io.events.at(-1)
      if (!n) pose = from
      await sleep(6)
      if (lose(turn, key)) continue
      const { observation } = turns[turn]
      pose = move(observation, pose, key)
      await send(key, null, null, pose, observation.rows, false)
      await sleep(-17)
    }
    await sleep(20)
    shown = spoil(await read())
    if (seen(shown)) return shown
    await sleep(180)
    throw Object.assign(Error('no visual acknowledgement for ' + list.at(-1)), { sent: list.length })
  }
  return io
}
const replayed = { decide: async (o) => structuredClone(turns[o.locked].decision), stop() {} }
test('moves in open air go out together, with every input, observation and landing of the full game unchanged', async () => {
  const one = fixture(),
    many = bursting()
  assert.equal((await race(one, replayed, draw(opening), { pps: 4 })).keys, 729)
  const result = await race(many, replayed, draw(opening), { pps: 4 })
  assert.equal(result.status, 'finish')
  assert.equal(result.keys, 729)
  const list = (io, type, field) => io.events.filter((e) => e.type === type).map((e) => e[field])
  assert.deepEqual(list(many, 'input', 'key'), list(one, 'input', 'key'))
  assert.deepEqual(list(many, 'request', 'observation'), turns.map((t) => t.observation))
  assert.equal(list(many, 'recovery', 'suffix').length, 0)
  assert(many.bursts > 100)
  const hd = many.events.filter((e) => e.type === 'input' && e.key === 'HD').map((e) => e.at)
  assert(hd.slice(1).every((at, i) => at - hd[i] >= 250))
})
test('keys are spread over the wait for the hard drop, which comes at the same time', async () => {
  const drops = async (even) => {
    const io = bursting(),
      burst = io.burst
    io.burst = (list, seen, deadline, tell, pause) => burst(list, seen, deadline, tell, even ? pause : 0)
    const result = await race(io, replayed, draw(opening), { pps: 4 })
    assert.equal(result.status, 'finish')
    assert.equal(result.keys, 729)
    return [io, io.events.filter((e) => e.type === 'input' && e.key === 'HD').map((e) => e.at)]
  }
  const [io, spread] = await drops(true),
    [, jump] = await drops(false)
  const total = (v) => v.at(-1) - v[0]
  assert(Math.abs(total(spread) - total(jump)) < 5)
  assert(spread.slice(1).every((at, i) => at - spread[i] >= 250))
  assert(io.pauses.filter((x) => x > 5).length > 50)
  assert(io.pauses.every((x) => x >= 0 && x <= 30))
})
test('a key lost in a burst is found on the screen and only the route changes', async () => {
  const lost = new Set()
  const io = bursting((turn, key) => {
    if (key === 'Hold' || lost.has(turn) || lost.size > 1) return false
    lost.add(turn)
    return true
  })
  const result = await race(io, replayed, draw(opening), { pps: 4 })
  assert.equal(result.locked, 159)
  assert.equal(lost.size, 2)
  assert.equal(io.events.filter((e) => e.type === 'recovery').length, 2)
  assert.deepEqual(
    io.events.filter((e) => e.type === 'request').map((e) => e.observation),
    turns.map((t) => t.observation),
  )
  assert.equal(io.events.filter((e) => e.type === 'input' && e.key === 'HD').length, 159)
  // Two misses, and the rest of the game goes one key at a time again.
  assert(io.bursts < 20)
})
test('a burst never leads to a hard drop on a wrong Hold, board, counter or preview', async () => {
  for (const spoil of [
    (f) => ({ ...f, hold: 'L' }),
    (f) => ({ ...f, rows: f.rows.map((m, i) => (i === 2 ? m ^ 4 : m)) }),
    (f) => ({ ...f, remaining: f.remaining - 1 }),
    (f) => ({ ...f, next: ['O', ...f.next.slice(1)] }),
  ]) {
    const io = bursting(() => false, spoil)
    await assert.rejects(race(io, replayed, draw(opening), { pps: 4 }), /unconfirmed position|mismatch|no safe route/)
    const last = io.events.findLastIndex((e) => e.type === 'incident')
    assert(last > 0 && !io.events.slice(last).some((e) => e.key === 'HD'))
  }
})
test('only moves that gravity cannot change are sent together', () => {
  const o = { ...opening, rows: Array(20).fill(0), garbage_rows: 0 }
  const p = spawn(o.rows, 'T')
  assert.deepEqual(airborne(o, p, ['Left', 'Left', 'CW', 'HD'], 0).keys, ['Left', 'Left', 'CW'])
  assert.deepEqual(airborne(o, p, ['Left', 'CW', 'SD', 'Right', 'HD'], 0).keys, ['Left', 'CW'])
  assert.equal(airborne(o, p, ['Left', 'HD'], 0), null)
  assert.equal(airborne(o, { ...p, y: 1 }, ['Left', 'Left', 'HD'], 0), null)
  // A tower beside the piece: one row lower the same two shifts are blocked.
  const rows = Array.from({ length: 20 }, (_, y) => (y < p.y ? 1 : 0))
  const end = airborne({ ...o, rows }, p, ['Left', 'Left', 'Left', 'HD'], 0)
  assert.equal(end, null)
})

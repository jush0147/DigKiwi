import test from 'node:test'
import assert from 'node:assert/strict'
import { givesUp, runSeries, shouldRestart, tooSlow } from './series.mjs'
import { launchArgs } from './desk.mjs'
import { sameFootprintRotation } from './keyboard.mjs'
import { RestartTransition } from './transition.mjs'
import { translated } from './native.mjs'
import { faultKind } from './recovery.mjs'
import { move, plan, spawn, cells } from './physics.mjs'
const settings = { strategy: 'kite', confirmed: true, bound: 175, pps: 4 }
const loss = { status: 'bound', locked: 150, remaining: 26, upper: 25 }
test('a changed overlay or unexpected countdown never authorizes F4', () => {
  const gate = new RestartTransition({ status: 'finish', remaining: 0 })
  for (const s of ['GO!', 'READY', 'Challenge', 'PAUSE', 'GAME OVER\nRetry?'])
    assert.throws(() => gate.observe({ captions: [s], remaining: null }, 0), /unexpected overlay/)
})
test('classify explicit topout and operation faults only, identity/guard/timeouts fail closed', () => {
  assert.equal(faultKind(Error('topout')), 'topout')
  for (const e of [
    'blur',
    'manual key or repeat',
    'game tab changed',
    'room or account changed',
    'missing keydown',
    'Screen canvas: obscured canvas',
    'clock rollback',
    'decision timeout',
    'unexpected overlay: challenge',
    'unknown fault',
  ])
    assert.equal(faultKind(Error(e)), 'fatal')
  for (const e of [
    'late visual acknowledgement',
    'Hold mismatch',
    'ground contact timeout',
    'no safe route',
    'unsupported pixel 12,124,172,255',
  ])
    assert.equal(faultKind(Error(e)), 'operation')
})
test('only a rigid translation of all three visible canvases may rebind the grid', () => {
  const a = {
    viewport: [900, 640],
    dpr: 1.25,
    pageX: 0,
    pageY: 0,
    parts: {
      board: { x: 123, y: 60, dx: 20, dy: 20 },
      hold: { x: 10, y: 60, dx: 20, dy: 20 },
      next: { x: 355, y: 60, dx: 20, dy: 20 },
    },
  }
  const b = structuredClone(a)
  for (const p of Object.values(b.parts)) p.y += 8
  assert(translated(a, b))
  for (const delta of [{ dpr: 1.5 }, { viewport: [900, 641] }, { pageY: 8 }])
    assert(!translated(a, { ...b, ...delta }))
  b.parts.next.y += 1
  assert(!translated(a, b))
  b.parts.next.y -= 1
  b.parts.board.dx += 1
  assert(!translated(a, b))
})
test('single, counted, timed and continuous modes keep Bound optional', () => {
  assert.equal(launchArgs(settings)[0], '--one-confirmed-game')
  for (const attempts of [2, 5, 'goal', 'time']) {
    const args = launchArgs({
      ...settings,
      attempts,
      bound: null,
      minutes: attempts === 'time' ? 12 : null,
      rate: 4,
      target: 170,
    })
    assert.deepEqual(args.slice(0, 2), ['--attempts', String(attempts)])
    assert(!args.includes('--one-confirmed-game'))
    assert(!args.includes('--bound'))
    assert(args.includes('--target'))
  }
  for (const attempts of [0, -2, 1.5, Infinity, NaN, '1', 'loop', null, 'time'])
    assert.throws(() => launchArgs({ ...settings, attempts }))
  for (const opt of [{ minutes: -1 }, { rate: 0 }, { rate: 13 }, { finishRate: 0 }, { target: 99 }])
    assert.throws(() => launchArgs({ ...settings, ...opt }))
})
const finish = { status: 'finish', remaining: 0, locked: 172 }
test('a Combo restart must match the attempt target and its remaining budget', () => {
  const result = {
    status: 'bound', locked: 114, remaining: 40, upper: 39, combo: { target: 159, supply_upper: 40 },
  }
  const opts = { attempts: 3, index: 1, bound: 159, result }
  assert(shouldRestart(opts))
  for (const bound of [null, 158, 166]) assert(!shouldRestart({ ...opts, bound }))
  for (const change of [{ locked: 120 }, { upper: 40 }, { upper: 38 }, { combo: {} }])
    assert(!shouldRestart({ ...opts, result: { ...result, ...change } }))
})

test('giving up early needs its own option, a series, the fitted player and a covered target', () => {
  const net = { ...settings, strategy: 'wide_v2_48_net', attempts: 'goal', bound: 161 }
  assert(!launchArgs(net).includes('--give-up'))
  assert(launchArgs({ ...net, giveUp: true }).includes('--give-up'))
  for (const change of [
    { attempts: 1 }, { bound: null }, { bound: 155 }, { bound: 181 }, { strategy: 'wide_v2' }, { giveUp: 1 },
  ])
    assert.throws(() => launchArgs({ ...net, giveUp: true, ...change }))
  assert(givesUp('wide_v2_48_net', 156) && givesUp('wide_v2_48_net', 180) && !givesUp('flux', 161))
})
test('the pace table grows with the lock, falls with the target and only speaks at its own locks', () => {
  const need = (target, locked) => tooSlow(target, { locked, remaining: 100 })
  for (let target = 156; target <= 180; target++) {
    for (let locked = 0; locked <= 160; locked++) {
      const rows = need(target, locked)
      assert.equal(rows !== null, locked >= 28 && locked <= 154 && locked % 7 === 0, target + ' ' + locked)
      if (rows === null) continue
      assert(Number.isInteger(rows) && rows > 0 && rows < locked && rows < 100)
      if (locked > 28) assert(rows > need(target, locked - 7))
      if (target > 156) assert(rows <= need(target - 1, locked))
      assert.equal(tooSlow(target, { locked, remaining: 100 - rows }), null)
      assert.equal(tooSlow(target, { locked, remaining: 101 - rows }), rows)
    }
  }
})
test('a slow game restarts only with the option on and the very row count of the table', () => {
  const slow = tooSlow(161, { locked: 70, remaining: 90 })
  const opts = {
    attempts: 3, index: 1, bound: 161, giveUp: true, result: { status: 'bound', locked: 70, remaining: 90, slow },
  }
  assert(shouldRestart(opts))
  assert(!shouldRestart({ ...opts, giveUp: false }))
  assert(!shouldRestart({ ...opts, index: 3 }))
  for (const change of [{ slow: slow + 1 }, { slow: null }, { locked: 71 }, { remaining: 100 - slow }])
    assert(!shouldRestart({ ...opts, result: { ...opts.result, ...change } }))
  // The proof still works next to it.
  assert(shouldRestart({ ...opts, result: { ...loss, locked: 140 } }))
})

test('early Bound, topout, ordinary finish and recoverable failures continue, target stops', () => {
  const allowed = (result) =>
    shouldRestart({ attempts: 'goal', bound: 175, index: 1, result, target: 170 })
  for (const r of [
    loss,
    finish,
    { status: 'operation' },
    { status: 'topout' },
    { ...loss, remaining: 100, locked: 0 },
  ])
    assert(allowed(r))
  for (const r of [
    { ...finish, locked: 170 },
    { status: 'stop' },
    { status: 'awaiting_replay' },
    { ...loss, upper: 26 },
    { status: 'error' },
  ])
    assert(!allowed(r))
})
test('time limit uses monotonic time, short runs are spaced and overruns do not bank credit', async () => {
  let t = 0
  const starts = []
  const signal = new AbortController().signal
  await runSeries({
    attempts: 'time',
    minutes: 1,
    bound: 175,
    signal,
    now: () => t,
    wait: async (ms) => {
      t += ms
    },
    play: async (i) => {
      starts.push(t)
      t += i === 2 ? 19000 : 500
      return loss
    },
  })
  assert.deepEqual(starts, [0, 10000, 29000, 39000, 49000, 59000])
})
test('ordinary finishes can continue, submission budget and cancellation both stop new entries', async () => {
  let t = 0,
    calls = 0
  await runSeries({
    attempts: 'time',
    minutes: 2,
    finishRate: 2,
    signal: new AbortController().signal,
    now: () => t,
    play: async () => {
      calls++
      t += 25000
      return finish
    },
  })
  assert.equal(calls, 2)
  for (const failure of ['abort', 'throw']) {
    const ac = new AbortController()
    let n = 0
    await assert.rejects(
      runSeries({
        attempts: 'goal',
        bound: 175,
        signal: ac.signal,
        play: async () => {
          n++
          if (failure === 'throw') throw Error('vision mismatch')
          ac.abort()
          return loss
        },
      }),
    )
    assert.equal(n, 1)
  }
})
test('stop repeated errors and keep bounded starts and target independent', async () => {
  for (const [attempts, outcomes] of [
    [1, [loss]],
    [3, [loss, finish, loss]],
    ['goal', [loss, finish, { ...finish, locked: 166 }]],
    [
      'goal',
      [
        { status: 'operation', reason: 'x' },
        { status: 'operation', reason: 'x' },
      ],
    ],
    ['goal', ['a', 'b', 'c'].map((reason) => ({ status: 'operation', reason }))],
  ]) {
    let t = 0,
      calls = 0
    await runSeries({
      attempts,
      bound: 175,
      target: 167,
      now: () => t,
      signal: new AbortController().signal,
      play: async () => {
        t += 30000
        return outcomes[calls++]
      },
    })
    assert.equal(calls, outcomes.length)
  }
})
test('no generic acknowledgement for a held picture, lateral input or wrong kick', () => {
  const rows = Array(20).fill(0)
  const p = { piece: 'S', r: 1, y: 7, x: 7 }
  const q = move({ rows }, p, 'Rot180')
  assert(!sameFootprintRotation('Left', p, p, rows))
  assert(!sameFootprintRotation('Rot180', p, p, rows))
  assert(!sameFootprintRotation('Rot180', p, q, rows))
  assert(!sameFootprintRotation('Rot180', p, { ...q, x: 8 }, rows))
})
test('observed S and Z floor kicks have identical footprints, then reach the selected tuck', () => {
  for (const [current, hold, stack, inputs, column, row, rotation] of [
    [
      'S',
      'T',
      [1019, 895, 959, 895, 1015, 991, 607, 194, 128],
      'Right Right Right Right CW SD Rot180 CCW HD',
      7,
      6,
      0,
    ],
    [
      'T',
      'Z',
      [959, 1007, 959, 1015, 895, 959, 895, 611, 545, 800],
      'Hold CW Right Right SD CW Rot180 SD CCW HD',
      7,
      6,
      1,
    ],
  ]) {
    const rows = stack.concat(Array(20 - stack.length).fill(0))
    const o = { current, hold, rows }
    let pose = spawn(rows, current),
      seen = 0
    const d = {
      action: 'play',
      piece: current === 'T' ? hold : current,
      column,
      row,
      rotation,
      inputs: inputs.split(' '),
    }
    for (const [i, key] of d.inputs.entries()) {
      plan(o, d, pose, i)
      const next = move(o, pose, key)
      if (key === 'Rot180') {
        assert(sameFootprintRotation(key, pose, next, rows))
        assert.notEqual(pose.r, next.r)
        assert.deepEqual(cells(pose).sort(), cells(next).sort())
        seen++
      }
      pose = next
    }
    assert.equal(seen, 1)
  }
})

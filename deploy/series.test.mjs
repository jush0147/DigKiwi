import test from 'node:test'
import assert from 'node:assert/strict'
import { runSeries, shouldRestart } from './series.mjs'
import { launchArgs } from './desk.mjs'
import { sameFootprintRotation } from './keyboard.mjs'
import { translated } from './native.mjs'
import { move, plan, spawn, cells } from './physics.mjs'
const settings = { strategy: 'kite', confirmed: true, bound: 175, pps: 4 }
const loss = { status: 'bound', locked: 150, remaining: 26, upper: 25 }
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
test('single game by default, no series without Bound, no mixed CLI launch modes', () => {
  assert.equal(launchArgs(settings)[0], '--one-confirmed-game')
  for (const attempts of [2, 5, 'goal']) {
    const args = launchArgs({ ...settings, attempts })
    assert.deepEqual(args.slice(0, 2), ['--attempts', String(attempts)])
    assert(!args.includes('--one-confirmed-game'))
    assert.throws(() => launchArgs({ ...settings, bound: null, attempts }))
  }
  for (const attempts of [0, -2, 1.5, Infinity, NaN, '1', 'loop', null])
    assert.throws(() => launchArgs({ ...settings, attempts }))
})
test('only progressed, certified Bound may restart, never after success or uncertainty', () => {
  const allowed = (result) => shouldRestart({ attempts: 'goal', bound: 175, index: 1, result })
  assert(allowed(loss))
  for (const changes of [
    { status: 'finish' },
    { status: 'awaiting_replay' },
    { status: 'error' },
    { status: 'stop' },
    { remaining: 100, locked: 0 },
    { locked: 4, remaining: 96 },
    { upper: -1 },
    { upper: 26 },
    { remaining: 0 },
    { locked: 176 },
    { locked: NaN },
    { locked: 0 },
    { upper: undefined },
  ])
    assert(!allowed({ ...loss, ...changes }))
})
test('series stops at selected attempts or first completion, abort and exception never retry', async () => {
  for (const [attempts, end] of [
    [1, 1],
    [3, 3],
    ['goal', 6],
    [12, 6],
  ]) {
    const seen = []
    const result = await runSeries({
      attempts,
      bound: 175,
      signal: new AbortController().signal,
      play: async (i) => {
        seen.push(i)
        return i === 6 ? { status: 'finish' } : loss
      },
    })
    assert.equal(result.status, end === 6 ? 'finish' : 'bound')
    assert.deepEqual(
      seen,
      Array.from({ length: end }, (_, i) => i + 1),
    )
  }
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

// Cross-check the 161st lock and everything after it using the release physics.
// These decisions are already made. Never pass an outcome back to the player.
import assert from 'node:assert/strict'
import { createInterface } from 'node:readline'
import { afterHold, plan, predict } from '../../deploy/physics.mjs'

for await (const line of createInterface({ input: process.stdin })) {
  const { suffix, cleared } = JSON.parse(line)
  const unavailable = []
  for (let i = 0; i < suffix.length; ++i) {
    const { observation: o, decision: d, glide } = suffix[i]
    const next = suffix[i + 1]?.observation
    assert.equal(o.locked, 160 + i)
    assert.equal(o.next.length, 5)
    if (o.locked >= 161) assert.equal(suffix[i].upper_161, 0)
    const held = afterHold(o, d.inputs[0] === 'Hold')
    assert.equal(held.piece, d.piece)
    let prediction
    try {
      prediction = predict(o, plan(o, d))
    } catch (err) {
      // The screen adapter cannot verify cells above the top row. Never
      // treat such a path as a verified finish, or discard the trajectory.
      if (!['unobservable lock', 'would cross deadline', 'obstructed spawn'].includes(err.message)) throw err
      unavailable.push([o.locked + 1, err.message])
      continue
    }
    if (glide) {
      assert.deepEqual(predict(o, plan(o, { ...d, inputs: glide })), prediction)
      assert.deepEqual(afterHold(o, glide[0] === 'Hold'), held)
    }
    if (next) {
      assert.equal(next.hold, held.hold)
      assert.deepEqual([next.current, ...next.next].slice(0, held.queue.length), held.queue)
      assert.equal(next.remaining, prediction.remaining)
      assert.equal(next.garbage_rows, prediction.garbage_rows)
      prediction.expected.forEach((row, j) => {
        if (row === null) assert.equal(next.rows[j].toString(2).replaceAll('0', '').length, 9)
        else assert.equal(next.rows[j], row)
      })
    } else assert.equal(100 - prediction.remaining, cleared)
  }
  console.log(JSON.stringify({ checked: suffix.length, unavailable }))
}

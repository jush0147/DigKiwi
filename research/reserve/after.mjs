// Only the current public spawn and one candidate route. No actual refill.
import { createInterface } from 'node:readline'
import assert from 'node:assert/strict'
import { spawn, move, predict } from '../../deploy/physics.mjs'

function encode({observation:o,inputs}) {
  assert.equal(o.next.length,5)
  assert(o.hold && inputs.at(-1)==='HD')
  let p=spawn(o.rows,o.current)
  for (const [i,k] of inputs.entries()) {
    assert(k!=='Hold'||i===0)
    assert(k!=='HD'||i===inputs.length-1)
    p=move(o,p,k)
  }
  const {expected,garbage_rows:g,digs,refill}=predict(o,p)
  if (expected.slice(g+6).some(x=>x)) return null
  // Never encode a replacement row. The known garbage suffix must agree.
  assert.deepEqual(expected.slice(refill,g),o.rows.slice(0,o.garbage_rows-digs))
  return {observation:o,swap:inputs[0]==='Hold',dig:digs,cap:expected.slice(g,g+6)}
}
for await (const line of createInterface({input:process.stdin})) {
  console.log(JSON.stringify(JSON.parse(line).map(encode)))
}

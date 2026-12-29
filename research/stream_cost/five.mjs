// Synthetic prefix, arbitrary legal continuation. The fixed inputs do not depend on it.
import {cells, plan, predict, afterHold, spawn} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'
const q = 'JOLISTZ' + 'JITOLSZ'
const holes = '060123456789'
const rows = [...holes.slice(0, 9)].reverse().map(h => 1023 ^ (1 << Number(h))).concat(Array(11).fill(0))
let o = {rows, locked:0, remaining:100, garbage_rows:9, hold:null, current:q[0], next:[...q.slice(1,6)]}
const trace = []
for (const [piece, rotation, column, y] of [
  ['O',0,3,0], ['L',2,0,-1], ['J',0,7,0], ['S',1,5,-1], ['T',1,0,-1]
]) {
  const held = piece !== o.current
  const a = afterHold(o, held)
  assert.equal(piece, a.piece)
  const dx = column - Math.min(...cells({...spawn(o.rows,piece),r:rotation}).map(p=>p[1]))
  const inputs = held ? ['Hold'] : []
  if (rotation) inputs.push(['','CW','Rot180','CCW'][rotation])
  inputs.push(...Array(Math.abs(dx)).fill(dx<0?'Left':'Right'), 'HD')
  const step = {action:'play',piece,rotation,column,row:o.garbage_rows+y,inputs}
  const v = predict(o, plan(o,step))
  const shown = 100 - o.remaining + o.garbage_rows
  for (let j=0;j<v.refill;j++) v.expected[v.refill-j-1] = 1023 ^ (1 << Number(holes[shown+j]))
  trace.push({o,step,digs:v.digs,cap:v.expected.slice(v.garbage_rows).filter(Boolean)})
  const i = v.locked + Number(a.hold!==null)
  assert.equal(q[i],a.queue[0])
  o = {rows:v.expected,locked:v.locked,remaining:v.remaining,garbage_rows:v.garbage_rows,hold:a.hold,
       current:q[i],next:[...q.slice(i+1,i+6)]}
}
assert.equal(o.remaining,97)
console.log(JSON.stringify(trace,null,2))

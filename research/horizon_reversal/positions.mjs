import assert from 'node:assert/strict'
import {input} from '../nested_deadlines/context.mjs'
import {case21} from '../nested_deadlines/cases.mjs'
import {read,observation} from '../one_more_dig/inputs.mjs'
import {replay} from '../attainable/motion.mjs'
import {types} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'

const cache={}
export function old(panel){
  return cache[panel]??=read('nested_deadlines/evidence/'+panel+'.jsonl').trim().split('\n').map(JSON.parse)
}
const holes=o=>o.rows.slice(0,o.garbage_rows).reverse().map(m=>Math.log2(1023^m)).join('')
export function position(panel,i){
  const item=panel==='wide21'?case21():input(panel,i)
  const {before,id,w,z}=item
  const [g,n,t]=id
  const r=old(panel)[i]
  assert.deepEqual(r.id,id)
  const {steps:[opening]}=replay(before,'',[w.m.split(',').map(Number)],false)
  assert.deepEqual(opening.cap,w.cap)
  assert.equal(opening.digs,0)
  assert.equal(opening.keys.at(-1),'HD')
  // The fixed opening restored nine rows. Only take the newly visible holes.
  const h=holes(observation(g,n,t+1).observation)
  assert.equal(h.length,9)
  assert(h.startsWith(holes(before))&&h.startsWith(r.holes))
  assert(!/(.)\1/.test(h))
  assert(before.remaining>=18&&w.g===9&&before.hold)
  assert.equal(z.held,opening.piece===before.current?before.hold:before.current)
  assert.equal(t%7,7-count[z.mask])
  assert.equal(z.q.length,5)
  assert.equal(z.q,before.next.join(''))
  return {panel,i,id,h,q:z.q,mask:z.mask,hold:z.held,cap:w.cap,before,opening}
}
export function start(v,h=v.h,u){
  const {before:o,cap,q,hold}=v
  assert(h.length===9&&!/(.)\1/.test(h))
  const rows=[...h].reverse().map(x=>1023^(1<<+x)).concat(cap)
  while(rows.length<20)rows.push(0)
  assert.equal(rows.length,20)
  assert(v.mask>>types.indexOf(u)&1)
  return {current:q[0],next:[...q.slice(1),u],hold,remaining:o.remaining,locked:o.locked+1,garbage_rows:9,rows}
}

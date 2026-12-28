// Construct concrete offline button sequences on a representative board.
import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
import {forms,types} from '../last_source/solver.mjs'

function initial(o){
  const rows=[...o.h].reverse().map(x=>1023^(1<<x))
  assert(rows.length<=o.g)
  while(rows.length<o.g)rows.unshift(rows[0]===1022?1021:1022)
  rows.push(...o.a)
  while(rows.length<20)rows.push(0)
  return {rows,hold:o.held,current:o.ready[0],next:[...o.ready.slice(1)],locked:0,
          remaining:50,garbage_rows:o.g}
}
export function complete(o,path,x){
  const route=path.map(s=>s.split('/').map(Number))
  const init=initial(o)
  function attempt(r){
    const {steps}=replay(init,x,r,false)
    if(!steps)return
    assert.equal(steps.reduce((n,s)=>n+s.digs,0),o.h.length)
    return {x,route:r,steps}
  }
  if(route.filter(m=>m[3]===-1).length===o.h.length)return attempt(route)
  assert.equal(route.length,6)
  let held=o.held
  for(const [j,[p]] of route.entries())if(types[p]!==o.ready[j])held=o.ready[j]
  for(const p of new Set([held,x]))for(const f of forms[p])if(f.rows[0]===1<<o.h.at(-1)){
    const r=attempt([...route,[types.indexOf(p),f.r,f.x,-1]])
    if(r)return r
  }
  assert.fail('no final dig')
}

import {records,observation} from './inputs.mjs'
import {solve} from './matrix.mjs'
import {menu} from './audit.mjs'
import assert from 'node:assert/strict'

// Conditional geometry only. No assumption about how often a history occurs.
export function sweep(panel,index) {
  const {z,w,id}=records(panel)[index]
  const scores=[],gaps=[]
  const o=observation(...id).observation
  const h=o.rows.slice(0,o.garbage_rows).reverse().map(v=>Math.log2(1023^v)).join('')
  assert.equal(h.slice(0,5),z.h)
  for(const c of '0123456789'){
    if(c===h[3]||c===h[5]){scores.push(null);continue}
    const variant={...z,h:z.h.slice(0,4)+c}
    const r=solve(variant,w)
    const high=solve(variant,w,'gravity')
    if(JSON.stringify(menu(r))!==JSON.stringify(menu(high)))gaps.push({c,keys:menu(r),gravity:menu(high)})
    assert.equal(r.legal,high.legal)
    scores.push(r.legal)
  }
  return {panel,index,id,holes:h,move:w.m,scores,gaps}
}

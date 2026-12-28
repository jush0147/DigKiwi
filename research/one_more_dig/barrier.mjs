import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
import {relaxed} from '../last_source/geometry.mjs'
import {records,observation} from './inputs.mjs'
import {letters} from './matrix.mjs'

// Rebuild the ordinary rows directly from the hand-drawn placements.
// No source masks, spawn, headroom, kick or accessibility test here.
function debt(cap,path,h) {
  let a=cap.slice()
  for(const s of path) {
    const [,b,...m]=s.split('/')
    for(let j=0;j<m.length;j++)if(+b+j>=0)a[+b+j]|=+m[j]
    a=a.filter(r=>r!==1023)
  }
  let missing=0
  for(let j=0;(a[j]>>h)&1;j++)for(let x=0;x<10;x++)
    if(!((a[j]>>x)&1))missing++
  return missing
}

export function verify(panel,index,h) {
  const {id,z,w,paths}=records(panel)[index]
  const {observation:original,mask}=observation(...id)
  assert.equal(mask,z.mask)
  const o={...original,rows:original.rows.slice()}
  o.rows[o.garbage_rows-5]=1023^(1<<h)
  assert.equal(o.next.join(''),z.q)
  assert.equal(z.h.slice(0,4)+h,
    o.rows.slice(0,o.garbage_rows).reverse().slice(0,5).map(r=>Math.log2(1023^r)).join(''))
  assert(o.rows.slice(0,o.garbage_rows).every((v,i)=>!i||v!==o.rows[i-1]))
  const step=w.m.split(',').map(Number)
  const {steps:[opening]}=replay(o,'',[step],false)
  assert.deepEqual(opening.cap,w.cap)
  assert.equal(opening.digs,0)
  const bound={},short={}
  for(const x of letters(z.mask)) {
    const {states,winners}=relaxed(z,w,x)
    const groups={}
    for(const route of winners){
      const cost=debt(w.cap,route,h)
      const k=route.length+'/'+cost
      groups[k]=(groups[k]||0)+1
      assert(cost>4*(6-route.length))
    }
    bound[x]={states,ways:winners.length,groups}
    if(paths[x]){
      const {steps}=replay(o,x,[step,...paths[x]],false)
      assert.deepEqual(steps[0],opening)
      assert.equal(steps.reduce((s,v)=>s+v.digs,0),4)
      short[x]=steps.slice(1).map(v=>v.keys)
    }else assert.equal(winners.length,0)
  }
  return {panel,index,id,observation:o,opening,bound,short}
}

export function barriers(reference,partial) {
  // The hand-drawn converse is only needed for losing openings.
  const cases=[[30,3],[31,9],[39,8],[40,6],[41,8]].map(([i,h])=>verify('reference',i,h))
  cases.push(verify('partial',130,1))
  const winners=[]
  for(const [panel,index,row] of [['reference',30,reference[30]],['partial',131,partial[131]]]){
    const {z,w,id}=records(panel)[index]
    const {observation:o}=observation(...id)
    const step=w.m.split(',').map(Number)
    const routes={}
    for(const [word,p]of Object.entries(row.proofs)){
      const {steps}=replay(o,word,[step,...p],false)
      assert.deepEqual(steps[0].cap,w.cap)
      assert.deepEqual(steps[1].keys,row.first[word[0]].buttons)
      assert.equal(steps.reduce((s,v)=>s+v.digs,0),5)
      routes[word]=steps.map(v=>v.keys)
    }
    assert.equal(Object.keys(routes).length,row.keys[1])
    winners.push({panel,index,id,observation:o,step,hold:z.held,routes})
  }
  return {cases,winners}
}

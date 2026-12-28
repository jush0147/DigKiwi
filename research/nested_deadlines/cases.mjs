import assert from 'node:assert/strict'
import {input} from './context.mjs'
import {fast} from './front.mjs'
import {solve} from '../one_more_dig/matrix.mjs'
import {menu} from '../one_more_dig/audit.mjs'
import {replay} from '../attainable/motion.mjs'
import {observation} from '../one_more_dig/inputs.mjs'

export function prior(item){
  const {z,w}=item
  const v={...z,h:z.h.slice(0,5)}
  const r=solve(v,w)
  const u=solve(v,w,'gravity')
  assert.deepEqual(menu(r),menu(u))
  return {...item,old:{roots:menu(r),keys:[r.fixed,r.legal,r.oracle]}}
}

export function case21(){
  const a=input('partial',53)
  const o=observation('blind',21,105)
  assert.equal(a.z.h,'784593')
  assert.equal(a.z.mask,127)
  assert.deepEqual(o.decision.inputs,['Hold','Left','Left','Left','Left','HD'])
  const m='1,0,0,1'
  const {steps:[s]}=replay(a.before,'',[m.split(',').map(Number)],false)
  assert.deepEqual(s.cap,[575,3,3])
  assert.deepEqual(s.keys,o.decision.inputs)
  assert.equal(a.z.held,'J')
  return prior({...a,panel:'wide21',i:0,id:['blind',21,105,'Wide'],w:{cap:s.cap,g:9,m}})
}

export const fifths='013456789'
export function sweep(fifth,col){
  const a=input('reference',col===8?39:40)
  assert.equal(a.before.garbage_rows,5)
  assert.equal(a.w.m,'1,0,'+col+',1')
  a.before.rows[0]=1023^(1<<fifth)
  const {steps:[s]}=replay(a.before,'',[a.w.m.split(',').map(Number)],false)
  assert.deepEqual(s.cap,a.w.cap)
  assert.equal(s.digs,0)
  // Only the five known holes are used to build the old root certificate.
  a.z.h='2042'+fifth
  const item=prior(a)
  const scores={}
  for(const sixth of '0123456789')if(sixth!==fifth){
    item.z.h='2042'+fifth+sixth
    const r=fast(item),u=fast(item,'gravity')
    const tight=JSON.stringify(r.curve)===JSON.stringify(u.curve)
    scores[sixth]={curve:r.curve,...(tight?{}:{upper:u.curve}),stats:r.stats}
  }
  return {fifth,col,short:item.old.keys[1],buttons:s.keys,scores}
}

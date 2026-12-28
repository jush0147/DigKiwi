import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {records,observation,read} from '../one_more_dig/inputs.mjs'
import {place} from '../first_split/engine.mjs'
import {bit,count,letters,solve} from '../one_more_dig/matrix.mjs'

export const residual=(mask,x)=>(mask^bit(x))||127
export const sixth=(o)=>o.rows.slice(0,o.garbage_rows).reverse().map(m=>Math.log2(1023^m)).join('').slice(0,6)
const cache={}
export function input(panel,i){
  if(!cache[panel])cache[panel]={
    data:records(panel),
    info:read('one_more_dig/evidence/'+panel+'.jsonl').trim().split('\n').map(JSON.parse)
  }
  const {data,info}=cache[panel]
  const {id,z,w}=data[i],old=info[i]
  const [g,n,t]=id
  const before=observation(g,n,t).observation
  const revealed=before.garbage_rows===5
  // When refilling, take only the sixth visible hole from the next
  // observation. All three openings have the same garbage transition.
  const h=sixth(revealed?observation(g,n,t+1).observation:before)
  assert.equal(h.length,6)
  assert.equal(h.slice(0,5),z.h)
  assert.notEqual(h[4],h[5])
  assert.equal(w.g,9)
  assert.equal(z.dig,0)
  assert.equal(z.q,before.next.join(''))
  assert.equal(old.move,w.m)
  assert.deepEqual(id,old.id)
  assert(old.match)
  const state={h,held:z.held,q:z.q,mask:z.mask,dig:0,t}
  return {panel,i,id,before,z:state,w:{cap:w.cap,g:w.g,m:w.m},old,revealed}
}

export function next({z,w},x,key){
  const step=key.split('/').map(Number)
  const [p,r,c,y]=step, piece=types[p]
  const f=forms[piece].find(v=>v.r===r&&v.x===c)
  assert(piece===z.q[0]||piece===z.held)
  const [cap,g]=place(w.cap,w.g,+z.h[0],f,y)
  const dig=Number(y===-1)
  const v={q:z.q.slice(1)+x,mask:residual(z.mask,x),h:z.h.slice(dig),
           held:piece===z.q[0]?z.held:z.q[0],dig}
  return {v,b:{cap,g},target:6-dig,step}
}

export function options(item,x) {
  const k=types.indexOf(x)
  return Object.entries(item.old.roots).filter(([,v])=>v[k])
    .map(([key,v])=>({key,mask:v[k],short:count[v[k]]}))
}
export function scalar(item,x,key,model='keys'){
  const {v,b,target}=next(item,x,key)
  return solve(v,b,model,0,target)
}

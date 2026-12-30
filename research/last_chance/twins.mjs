// Legal constructions. Two plays of the same first bag, different location of the J.
import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {distance} from '../lifeline/floor.mjs'
import {cells,spawn,move} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}

function trial(base,x){
  const k=base.reduce((n,p)=>n+({i:1,I:4,L:3,O:2})[p],2)
  const first=base.join('').toUpperCase()+'TJZ'
  const bag=first+[...'OSILJT'].filter(p=>!first.includes(p)).join('')
  assert.equal(new Set(bag).size,7)
  const q=bag+'ITJZOLS'
  const init={rows:[...Array.from({length:9},(_,i)=>1023^(1<<i)),...Array(11).fill(0)],
    remaining:100,garbage_rows:9,locked:0,current:q[0],hold:null,next:[...q.slice(1,6)]}
  const path=[]
  let y=0
  for (const p of base){
    const [r,left,h]=({i:[0,4,1],I:[1,7,4],L:[3,6,3],O:[0,6,2]})[p]
    path.push([types.indexOf(p.toUpperCase()),r,left,y])
    y+=h
  }
  path.push([2,2,6,y],[5,0,x,k])
  const {steps}=replay(init,q.slice(6),path,false)
  assert(steps&&steps.every(s=>s.digs===0))
  const cap=steps.at(-1).cap
  const o={...init,rows:init.rows.slice(0,9).concat(cap,Array(11-cap.length).fill(0)),
    locked:path.length,current:'Z',next:[...q.slice(path.length+1,path.length+6)]}
  const next=o.next[0]
  assert(next==='O'||next==='S')
  const possible=[]
  for(const p of ['Z',next])for(const f of forms[p]){
    if(f.rows[0]!==256||f.rows.some((m,i)=>i&&(m&cap[i-1])))continue
    possible.push({p,x:f.x,r:f.r,gravity:distance(cap,9,8,f,-1,true)})
  }
  assert.equal(possible.length,1)
  const keys=['Right','Right','Right','Right','SD','CW','HD']
  let v=spawn(o.rows,'Z')
  for(const key of keys.slice(0,5))v=move(o,v,key)
  const tests=rules.minos.Z.kicks['>1'].map(([dy,dx])=>
    cells({...v,r:1,y:v.y+dy,x:v.x+dx}).filter(([i,j])=>j<0||j>=10||i<0||(o.rows[i]>>j&1)))
  const kick=1+tests.findIndex(v=>!v.length)
  const cw=move(o,v,'CW'),hd=move(o,cw,'HD')
  const proof=replay(init,q.slice(6),[...path,[4,1,8,-1]],false)
  assert.equal(Boolean(proof.steps),x===5)
  assert.equal(Number.isFinite(possible[0].gravity),x===5)
  if(x===5)assert.deepEqual(proof.steps.at(-1).keys,keys)
  return {k,q,init,path,steps,o,possible,tests,kick,afterTurn:cells(cw),afterDrop:cells(hd),keys}
}
const out=[]
for(const base of [[],['i'],['O'],['L'],['I'],['O','L'],['I','O']]){
  const a=trial(base,4),b=trial(base,5)
  assert.deepEqual({...a.o,rows:a.o.rows.slice(0,9+a.k)},{...b.o,rows:b.o.rows.slice(0,9+b.k)})
  out.push([a,b])
}
console.log(JSON.stringify(out))

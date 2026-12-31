import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {query} from '../return_path/query.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,spawn,move,afterHold} from '../../deploy/physics.mjs'
import {solve,mask} from './solve.mjs'

function lookup(root){
  const {o,first,pool}=root,table={}
  const {proofs}=solve(o,{witness:true})
  for(const [key,list] of Object.entries(proofs)){
    const [n,id]=key.split(':')
    if(n!=='6'||id!==first)continue
    for(const [letter,route] of Object.entries(list)){
      if(table[letter])continue
      const {steps}=replay(o,letter,route.map(s=>s.split('/').map(Number)),false)
      assert(steps&&steps.every(s=>s.keys.length<=40))
      assert.deepEqual(steps[0].keys,root.arms[0].keys[0])
      table[letter]=steps.map(s=>s.keys)
    }
  }
  assert.equal(mask(Object.keys(table).join('')),root.F)
  return table
}
const {root,tests}=JSON.parse(readFileSync(0))
const {o}=root,plans=lookup(root)
const cases=tests.map(({q,h},i)=>({q,h,i,s:o,trace:[],script:root.arms[0].keys}))
for(let t=0;t<210-o.locked;t++){
  const active=cases.filter(c=>c.s.remaining&&!c.error)
  if(!active.length)break
  for(const c of active)if(t===1)c.script=plans[c.s.next[4]]??c.script
  const calls=active.filter(c=>t>=c.script.length)
  const ans=query(process.argv[2],calls.map(c=>c.s))
  let j=0
  for(const c of active){
    const {q,h,s}=c
    assert.equal(q.slice(t,t+6),s.current+s.next.join(''))
    const w=t>=c.script.length?ans[j++]:null
    if(w&&w.action!=='play'){c.error=w;continue}
    const keys=w?w.inputs:c.script[t]
    const p=w?plan(s,w):keys.reduce((p,k)=>move(s,p,k),spawn(s.rows,s.current))
    const a=afterHold(s,keys[0]==='Hold')
    assert.equal(p.piece,a.piece)
    const b=predict(s,p),rows=b.expected
    for(let k=0;k<b.garbage_rows;k++){
      const r=b.garbage_rows-1-k,v=1023^(1<<h[o.remaining-b.remaining+k])
      if(rows[r]===null)rows[r]=v
      assert.equal(rows[r],v)
    }
    c.trace.push(keys)
    c.s={locked:b.locked,current:q[t+1],next:[...q.slice(t+2,t+7)],hold:a.hold,remaining:b.remaining,
         garbage_rows:b.garbage_rows,rows}
  }
  assert.equal(j,ans.length)
}
console.log(JSON.stringify(cases.map(c=>({i:c.i,trace:c.trace,forced:c.script.length,final:c.s,error:c.error}))))

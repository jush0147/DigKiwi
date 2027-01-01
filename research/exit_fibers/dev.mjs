import {enumerate}from './worlds.mjs'
import {samples}from './source.mjs'
import {tree,score}from './menu.mjs'
import {weight}from '../hidden_price/routes.mjs'
import {readFileSync}from 'node:fs'
import assert from 'node:assert/strict'
const old=new Map(readFileSync('../hidden_price/results/extra.jsonl','utf8').trim().split('\n').map(JSON.parse).map(r=>[[r.i,r.t].join(),r.scores.NEL[2]]))
const tally=new Float64Array(512)
for(let i=0;i<128;i++){
  for(const o of samples(i,'../hidden_price/blind')){
    const {items,bag,last}=enumerate(o)
    const t=o.locked
    const {values,head,edges,hist,static:fixed}=score(tree(items))
    const key=[i,t].join()
    if(old.has(key)){
      assert.equal(values.full,old.get(key))
      old.delete(key)
    }
    if(!items.length)continue
    const unit=bag.length*(18-weight(last))*272
    fixed.forEach((v,j)=>{tally[j]+=v/unit})
    console.log(JSON.stringify({i,t,unit,...values,head:head.length,edges,hist,half:fixed[31]}))
  }
}
assert(!old.size)
console.error(JSON.stringify([...tally.keys()].sort((a,b)=>tally[b]-tally[a]).slice(0,10).map(j=>[j,tally[j]])))

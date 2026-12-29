// Exact small-game check. Explicitly enumerate outcome sets without
// dominance pruning and compare all 256 corners of each eight-event game.
import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {join,together,either,gap,best} from './policies.mjs'
import {weight} from './choose.mjs'
import {right} from './right.mjs'
import {fixed} from './fixed.mjs'
import {adjustable} from './range.mjs'
const dir=process.argv[2]
let seed=329156
function rand(n){
  seed=(Math.imul(1664525,seed)+1013904223)>>>0
  return Math.floor(seed/2**32*n)
}
const events=[123,213,901,1192,1243,2010,2430,2989]
const ids=m=>events.filter((_,i)=>m>>i&1)
function gen(u,depth){
  const pick=depth?rand(5):0
  if(pick===0){
    const m=rand(256)&u
    return {list:[m],family:join(ids(m))}
  }
  const split=pick<=2
  const h=rand(256)&u
  const a=gen(split?h:u,depth-1),b=gen(split?u^h:u,depth-1)
  const list=split?a.list.flatMap(x=>b.list.map(y=>x|y)):a.list.concat(b.list)
  return {list:[...new Set(list)],family:(split?together:either)([a.family,b.family])}
}
const weights=Array.from({length:256},(_,m)=>ids(m).reduce((a,k)=>a+weight(k),0))
let branches=0,breaks=0
const pairs=4000
for(let i=0;i<pairs;i++){
  let a=gen(255,6),b=gen(255,6)
  const value=x=>Math.max(...x.list.map(m=>weights[m]))
  if(value(a)<value(b))[a,b]=[b,a]
  let expected=-Infinity
  for(let high=0;high<256;high++){
    const max=u=>Math.max(...u.list.map(m=>weights[m]+weights[m&high]))
    expected=Math.max(expected,max(b)-max(a))
  }
  const z=gap(a.family,b.family)
  assert.equal(z.score,expected)
  branches+=z.branches
  breaks+=z.breaks
  const inclusion=b.list.every(q=>a.list.some(p=>(p&q)===q))
  // Direct max-min and min-max on all raw policies. The common
  // support is irrelevant to reversal, so cancel it first.
  function cost(p,q){
    const lost=weights[q&~p]
    return lost?weights[p&~q]/lost:Infinity
  }
  const pack=(x,y)=>x/y
  const single=Math.max(...a.list.map(p=>Math.min(...b.list.map(q=>cost(p,q)))))
  const flex=Math.min(...b.list.map(q=>Math.max(...a.list.map(p=>cost(p,q)))))
  assert.equal(pack(...fixed(a.family,b.family).radius),single)
  assert.equal(pack(...right(a.family,b.family).radius),single)
  const proof={universal:inclusion,flex:expected,base:value(a),
    rows:{b:{type:inclusion?'covered':expected>0?'factor2':'incompatible'}}}
  assert.equal(pack(...adjustable(a.family,{b:b.family},proof).flex),flex)
  assert.equal(gap(a.family,b.family,Math.floor(best(a.family).score/256)+1).score<=0,inclusion)
}
const result={pairs,corners:pairs*256,branches,breaks}
console.log(result)
writeFileSync(dir+'/tiny.json',JSON.stringify(result)+'\n')

// Offline root valuation from a public state. No seed or full future word.
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {types} from '../last_source/solver.mjs'
import {evaluator,terminals} from '../conditional_covers/query.mjs'
import {letters} from '../one_more_dig/matrix.mjs'
import {projection} from './rows.mjs'
import {run} from './language.mjs'

export function price({current,hold,next,bagBeforeLast,holes,cap},weights){
  assert([current,hold].every(t=>typeof t==='string'&&t.length===1&&types.includes(t)))
  assert(/^[IOTSZJL]{5}$/.test(next)&&typeof next==='string')
  assert(typeof holes==='string'&&/^\d{9}$/.test(holes)&&!/(.)\1/.test(holes))
  assert(/^(?!.*(.).*\1)[IOTSZJL]{1,7}$/.test(bagBeforeLast)&&typeof bagBeforeLast==='string')
  assert(Array.isArray(cap)&&cap.length<=11&&cap.every(m=>Number.isInteger(m)&&m>0&&m<1023))
  assert(weights.length===4&&weights.every(w=>Number.isInteger(w)&&w>=0&&w<=1e6)&&weights.some(Boolean))
  const mask=[...bagBeforeLast].reduce((s,p)=>s|1<<types.indexOf(p),0)
  const j=letters(mask).indexOf(next[4])
  assert(j>=0,'last preview must belong to the prior remaining bag')
  const pos={h:holes,hold,q:current+next.slice(0,4),mask,cap}
  const two=projection(pos,2),three=projection(pos,3)
  const data=run(pos,(a,d,k)=>k?two.filter(a,d,k):three.filter(a,d,k))
  const cases=data.width[1]
  if(!data.tree[0].length)return {cases,best:0,winners:[]}
  const ev=evaluator(data.tree,data,terminals(data))
  const pay=new Float64Array(5*data.width[0])
  for(let i=0;i<pay.length;i+=5)for(let r=1;r<=4;r++)pay[i+r]=pay[i+r-1]+weights[r-1]
  const best=ev.run(pay)[j]
  const winners=[]
  if(best)for(const [k,{key}] of data.tree[0][0].actions.entries())if(ev.actions[k][j]===best){
    const [p,rotation,column,y]=key.split('/').map(Number)
    winners.push({piece:types[p],rotation,column,row:9+y})
  }
  return {cases,best,winners}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  console.log(JSON.stringify(price(JSON.parse(readFileSync(0,'utf8')),process.argv.slice(2).map(Number))))
}

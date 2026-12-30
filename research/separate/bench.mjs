// Equal task on both sides: a single yes/no feasibility bit per first.
import {roots,actions} from './engine.mjs'
import {filter} from './progress.mjs'
import {moves,legal} from '../return_path/paths.mjs'
import {mass} from '../exit_control/paths.mjs'
import {pair} from './separate.mjs'
import assert from 'node:assert/strict'
import {cpus} from 'node:os'
function direct(z,first){
  let supported=0
  const top=mass(z.a)
  const live=first.map(a=>{
    for(const b of moves(z,a)){
      supported++
      if(b.d&&mass(b.a)<=top&&legal(z,a,b))return true
    }
    return false
  })
  return {live,supported}
}
const at=()=>performance.now()
const runs=[]
for(let n=0;n<3;n++){
  const times=[0,0,0],samples=[[],[],[]]
  let supported=0,fast=0,count=0,half=0
  for(const x of roots()){
    const {first}=actions(x)
    const {z}=x
    const order=(x.t+n)%2?[1,0,2]:[0,1,2]
    const res=[]
    for(const j of order){
      const start=at()
      res[j]=j===0?direct(z,first):j===1?filter(z,first):first.map(a=>pair(z,a))
      const ms=at()-start
      samples[j].push(ms)
      times[j]+=ms
    }
    assert.deepEqual(res[0].live,res[1].live)
    supported+=res[0].supported
    fast+=res[1].s.supported
    count+=first.length
    half+=res[2].filter(x=>x&&!x[0].cols).length
    assert(res[2].every(Boolean))
  }
  runs.push({times,supported,fast,count,half,perWindowMs:samples.map(a=>{
    a.sort((a,b)=>a-b)
    return [.5,.95,.99,1].map(p=>a[Math.ceil(p*a.length)-1])
  })})
}
console.log(JSON.stringify({node:process.version,cpu:cpus()[0].model,order:['direct','indexed','pair'],runs},null,2))

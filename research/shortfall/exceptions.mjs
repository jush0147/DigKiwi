// Distinguish an impossible entry from an impossible continuation when
// removing motion tests would make the gate look harmless.
import {lines} from '../separate/archive.mjs'
import {matrix,mass,enumerate} from '../exit_control/paths.mjs'
import {key,moves,legal} from '../return_path/paths.mjs'
import {upper} from './relaxed.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const results=[]
for(const {i,t,dug,possible} of JSON.parse(readFileSync('results/challenge.json'))){
  if(!possible)continue
  const z=matrix(lines('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz')[t].observation)
  const s={...z,d:0,t:0},ends=new Map()
  for(const a of moves(z,s))for(const b of moves(z,a)){
    if(!b.d||mass(b.a)>mass(z.a))continue
    const end=key(b),ok=legal(z,s,a)&&legal(z,a,b)
    if(ok||!ends.has(end))ends.set(end,{a,b,ok})
  }
  let reachable=0,nodes=0
  const optimistic=[]
  for(const [end,{a,b,ok}] of ends){
    const free=upper(z.q,z.H,{end},6,dug).exceeds
    if(free)optimistic.push({end,ok,steps:[a.step,b.step]})
    if(!ok)continue
    reachable++
    // Check even the pairs already excluded by the second upper solver.
    const test=enumerate({...b,H:z.H.slice(b.d),q:z.q.slice(2),rem:z.rem-b.d},dug-b.d,4,{budget:10000000})
    assert(!test.timeout&&!test.found.length)
    nodes+=test.nodes
  }
  assert(reachable&&optimistic.length)
  results.push({i,t,dug,reachable,optimistic,nodes})
}
console.log(JSON.stringify(results))

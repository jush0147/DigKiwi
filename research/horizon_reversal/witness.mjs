import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
import {words} from './solve.mjs'
import {start} from './positions.mjs'

// Extract a policy for a fixed first action and single deadline. Only
// winning words need storage. Uncovered branches do not count as wins.
export function witness(v,h,k,u,r,key){
  const all=words(v.mask,k-3),out={},history=new Map()
  const board=start(v,h,u),cell=r.roots[key]
  let locks=0
  for(const [i,word] of all.entries()){
    if(word[0]!==u||!cell||!(cell.win>>BigInt(i)&1n))continue
    const route=r.route(key,i)
    const {steps}=replay(board,word.slice(1),route,false)
    assert(steps&&steps.length<=k+2&&steps.at(-1).digs===1)
    assert.equal(steps.reduce((s,a)=>s+a.digs,0),k)
    for(const [t,a] of steps.entries()){
      const prefix=t+'/'+word.slice(0,t+1)
      if(!history.has(prefix))history.set(prefix,a.keys)
      assert.deepEqual(history.get(prefix),a.keys)
    }
    locks+=steps.length
    out[word]=steps.map(a=>a.keys)
  }
  return {h,k,u,key,locks,routes:out}
}

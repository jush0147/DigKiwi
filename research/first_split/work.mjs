import { search, guided } from './engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {initial} from './check.mjs'
import {types} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'

// Counts for a constructive answer without auditing the upper bound.
// The unfiltered solver uses the same direct-drop shortcut inside BFS.
export function work(records,saved){
  const title='group i t j raw_calls screened_calls raw_bfs screened_bfs certified guided_calls guided_bfs checked_edges'
  const lines=[title.replaceAll(' ', ',')]
  for (const [j,[g,i,t,k,z,w]] of records.entries()){
    const r=saved[j]
    assert.deepEqual([g,i,t,k],[r[0],+r[1],+r[2],+r[3]])
    const raw=search(z,w,'keys')
    assert.equal(raw.mask,+r[12])
    assert.equal(raw.until,+r[13])
    if(r[7]==='open')assert.equal(raw.counts.visits,+r[18])
    const walks=raw.counts.walks
    const a=guided(z,w)
    assert.equal(a.result.mask,raw.mask)
    assert.equal(a.result.until,raw.until)
    let shared
    for(let u=0;u<7;u++)if(raw.mask>>u&1){
      const route=a.result.proof[u]
      const prefix=route.slice(0,raw.until)
      if(shared)assert.deepEqual(prefix,shared)
      shared=prefix
      const {steps}=replay(initial(z,w,types[u]),'',route,false)
      assert(steps&&steps.length===route.length&&steps.length<=6)
      assert.equal(steps.reduce((n,s)=>n+s.digs,0),4)
      assert.equal(steps.at(-1).digs,1)
    }
    lines.push([g,i,t,k,raw.counts.visits,+r[17]+Number(r[18]),walks,r[7]==='open'?walks:0,
                +a.direct,a.visits,a.walks,a.edges].join(','))
  }
  return lines.join('\n')+'\n'
}

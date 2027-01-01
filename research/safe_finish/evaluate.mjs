// Offline host glue. On each query we finish compiling policies before
// comparing any of them to the observed draws. Each certificate is a fork
// of unchanged Wide. The scheduler selects forks by public time only.
import {readFileSync} from 'node:fs'
import {performance} from 'node:perf_hooks'
import {eligible,policy} from './public.mjs'
import assert from 'node:assert/strict'
export function evaluate(tr){
  const rows=[]
  for(const {observation:o,decision:d}of tr){
    if(!eligible(o,d))continue
    const start=performance.now()
    const r=policy(o,d)
    r.ms=performance.now()-start
    rows.push(r)
  }
  for(const r of rows)for(const p of r.certs){
    const t=r.t
    const x=tr[t+1].observation.next[4]
    const y=tr[t+2].observation.next[4]
    const w=x+y
    assert(p.bag.includes(w))
    p.actual=w
    p.keys=[p.firstKeys]
    if(p.afterX[x])p.keys.push(p.afterX[x])
    if(p.afterXY[w])p.keys.push(...p.afterXY[w])
    p.deadline=t+p.h
  }
  return rows
}
if(process.argv[1]===import.meta.filename){
  const tr=readFileSync(0,'utf8').trim().split('\n').map(JSON.parse)
  tr.pop()
  console.log(JSON.stringify(evaluate(tr)))
}

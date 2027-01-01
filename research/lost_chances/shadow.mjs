// Register once per public deadline and absolute target. The checker is
// dormant until all needed pieces are visible. It never changes the play.
import {inspect} from './veto.mjs'
import {performance} from 'node:perf_hooks'
import assert from 'node:assert/strict'
export function check(tr,windows){
  const jobs=new Map()
  for(const v of windows){
    const T=v.t+7+v.m,target=tr[v.t].observation.remaining-5-v.m
    const key=T+'/'+target
    if(!jobs.has(key))jobs.set(key,{T,target,times:[],calls:[]})
    const job=jobs.get(key)
    job.times.push(v.t)
    v.job=key
  }
  for(const job of jobs.values()){
    const {T,target}=job
    for(let j=T-6;j<T&&tr[j];j++){
      const {observation:o,decision:d}=tr[j]
      if(o.remaining<=target)break
      const modes=(j+target)%2?[true,false]:[false,true]
      const call={t:j,D:o.remaining-target,L:T-j}
      for(const geom of modes){
        const start=performance.now()
        const r=inspect(o,T,target,d,geom)
        const ms=performance.now()-start
        if(geom){call.relaxed=r.status;call.geomMs=ms}
        else Object.assign(call,{...r,ms})
      }
      job.calls.push(call)
      if(call.status!=='live')break
    }
    const last=job.calls.at(-1)
    job.at=last?.status==='veto'?last.t+1:null
  }
  for(const v of windows)if(!v.missing){
    const job=jobs.get(v.job)
    assert.equal(job.at,v.late?v.t+v.kill:null)
    assert.equal(job.calls[0]?.status!=='dead',v.sequence.at(-1).survives)
  }
  return [...jobs.values()]
}

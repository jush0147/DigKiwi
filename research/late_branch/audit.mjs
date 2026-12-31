// Run with the directory and a second argument to select library mode.
import {run,stream,report,read,seeds} from '../option_value/replay.mjs'
import {correct} from './correct.mjs'
import {plan} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'

const limit=Number(process.argv[3]||seeds.length)
let queries=0
for(let game=0;game<limit;game++){
  const id=String(game).padStart(2,'0')
  const rows=read(id+'.jsonl.gz').split('\n').map(JSON.parse)
  const end=rows.pop()
  const {windows,first,fork}=JSON.parse(read(id+'.json.gz'))
  const trace=rows.map(v=>[v.observation,v.decision.inputs])
  const tape=stream()
  assert(end.seed===seeds[game]&&end.bound===null&&end.strategy==='wide'&&end.source==='reject'&&end.limit===240)
  for(const {observation:o,decision:d} of rows)if(d.action==='play')plan(o,d)
  run('wide',{trace,pieces:end.pieces,status:end.status,remaining:100-end.cleared},tape)
  report.starts++
  let at=0,candidate=null
  for(let t=0;t<rows.length;t++){
    const {observation:o,decision:d}=rows[t]
    if(!o.hold||o.garbage_rows<7||t>231||d.action!=='play')continue
    const w=windows[at++]
    assert.equal(w.summary[0],t)
    if(!rows[t+3]||rows[t+3].decision.action!=='play'){assert.equal(w.status,-1);continue}
    const {observation:h,decision:b}=rows[t+3]
    const k=7-o.remaining+h.remaining
    const q=correct(h,b,k)
    queries++
    assert.equal(q.status,w.status)
    assert.equal(w.hit,o.remaining-(rows[t+9]?.observation.remaining??100-end.cleared)>=7)
    if(q.status===3){
      assert.equal(w.last,3)
      if(!candidate)candidate={t:t+3,k,route:q.route,keys:q.keys}
    }
  }
  assert.equal(at,windows.length)
  assert.deepEqual(candidate,first)
  if(!first){assert(!fork);continue}
  report.triggered++
  const {t,k,keys,route}=first
  const changed={...fork,trace:[...trace.slice(0,t),...fork.trace]}
  assert.deepEqual(fork.trace[0][0],trace[t][0])
  assert.equal(changed.pieces,changed.trace.length)
  for(const [j,[p,rotation,column,y]] of route.entries()){
    const [o,a]=fork.trace[j]
    assert.deepEqual(a,keys[j])
    plan(o,{action:'play',piece:'IOTSZJL'[p],rotation,column,row:y+o.garbage_rows,inputs:a})
  }
  const remain=(tr,left)=>tr[t+6]?.[0].remaining??left
  assert(trace[t][0].remaining-remain(trace,100-end.cleared)<k)
  assert(trace[t][0].remaining-remain(changed.trace,changed.remaining)>=k)
  run('actual',changed,tape)
}
const {starts,triggered,wide,actual,keys}=report
console.log(JSON.stringify({starts,triggered,wide,actual,keys,queries},null,2))

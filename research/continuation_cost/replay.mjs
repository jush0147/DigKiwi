// Reuse the baseline streams when replaying every branch.
import {run,stream,report,read,seeds} from '../option_value/replay.mjs'
import assert from 'node:assert/strict'
import {cells} from '../../deploy/physics.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import rules from '../../support/guideline.json' with {type:'json'}
const shifts=[]
function shifted(i,t,k){
  return (o,j)=>{
    const [y,x]=rules.minos[o.current].spawn
    const p={piece:o.current,r:0,y,x}
    assert(cells(p).some(([r,c])=>r===19 && (o.rows[r]>>c&1)))
    p.y++
    assert(cells(p).every(([r,c])=>r>=20||!(o.rows[r]>>c&1)))
    if(t!==null)shifts.push([i,t,k,j])
    return p
  }
}
for(const [i,seed] of seeds.entries()){
  const id=String(i).padStart(2,'0')
  const rows=read(id+'.jsonl.gz').split('\n').map(v=>JSON.parse(v))
  const end=rows.pop()
  assert.equal(end.seed,seed)
  const a={trace:rows.filter(r=>r.decision.action==='play').map(r=>[r.observation,r.decision.inputs]),
    status:end.status,pieces:end.pieces,remaining:100-end.cleared}
  const s=stream()
  run('wide',a,s,null,shifted(i,null,0))
  const data=JSON.parse(gunzipSync(readFileSync(process.argv[3]+'/'+id+'.json.gz')))
  for(const [t,arms] of data)for(const [k,b] of arms.entries()){
    assert.deepEqual(b.trace[0][0],rows[t].observation)
    run('actual',b,s,null,shifted(i,t,k))
  }
}
console.log(JSON.stringify({baseline:report.wide,locks:report.actual,combinedKeys:report.keys,shifts}))

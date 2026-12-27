import {run,stream,report,read,seeds} from '../option_value/replay.mjs'
import assert from 'node:assert/strict'
import {cells} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
const shifts=[]
for(const [i,seed] of seeds.entries()){
  const rows=read(String(i).padStart(2,'0')+'.jsonl.gz').split('\n').map(v=>JSON.parse(v))
  const end=rows.pop()
  assert.equal(end.seed,seed)
  const a={trace:rows.map(r=>[r.observation,r.decision.inputs]),status:end.status,
    pieces:end.pieces,remaining:100-end.cleared}
  const s=stream()
  run('wide',a,s,null,(o,j)=>{
    const [y,x]=rules.minos[o.current].spawn
    const p={piece:o.current,r:0,y,x}
    assert(cells(p).some(([r,c])=>r===19 && (o.rows[r]>>c&1)))
    p.y++
    assert(cells(p).every(([r,c])=>r>=20||!(o.rows[r]>>c&1)))
    shifts.push([i,0,0,j])
    return p
  })
  if(end.status==='finish')assert.equal(s.h.size,100)
}
console.log(JSON.stringify({locks:report.wide,keys:report.keys,shifts}))

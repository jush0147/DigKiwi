import {run,stream,report,read,seeds} from '../option_value/replay.mjs'
import assert from 'node:assert/strict'
import {cells} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
const shifts=[]
for(const [i,seed] of seeds.entries()){
  const name=String(i).padStart(2,'0')
  const rows=read(name+'.jsonl.gz').split('\n').map(r=>JSON.parse(r))
  const end=rows.pop()
  assert.equal(end.seed,seed)
  const [choice,other]=JSON.parse(read(name+'.json.gz'))
  const a={trace:rows.map(r=>[r.observation,r.decision.inputs]),status:end.status,
           pieces:end.pieces,remaining:100-end.cleared}
  const s=stream()
  function verify(game,group,arm){
    run(group,game,s,null,(o,j)=>{
      const [y,x]=rules.minos[o.current].spawn
      const p={piece:o.current,r:0,y,x}
      assert(cells(p).some(([r,c])=>r===19 && (o.rows[r]>>c&1)))
      p.y++
      assert(cells(p).every(([r,c])=>r>=20||!(o.rows[r]>>c&1)))
      shifts.push([i,0,arm,j])
      return p
    })
    if(game.status==='finish')assert.equal(s.h.size,100)
  }
  verify(a,'wide',0)
  if(choice){
    const t=choice.t
    assert.deepEqual(other.trace[0][0],a.trace[t][0])
    assert.deepEqual(other.trace[0][1],choice.keys)
    const b={...other,trace:[...a.trace.slice(0,t),...other.trace]}
    verify(b,'actual',1)
    const after=b.trace[t+1][0],old=a.trace[t+1][0]
    assert.deepEqual({...after,rows:[]},{...old,rows:[]})
    assert.deepEqual(after.rows.slice(0,after.garbage_rows),old.rows.slice(0,old.garbage_rows))
    report.triggered++
  }else assert.equal(other,null)
  report.starts++
}
console.log(JSON.stringify({games:report.starts,changes:report.triggered,locks:report.actual+report.wide,keys:report.keys,shifts}))

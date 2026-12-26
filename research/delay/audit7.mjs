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
  const result=JSON.parse(read(name+".json.gz"))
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
  if(result){
    const {first:c,logs,single,kept}=result
    const t=c.t
    assert.equal(!!kept,logs.some(([d,m])=>m.changed))
    for(const [j,r] of [single,kept].entries()){
      if(!r)continue
      assert.deepEqual(r.trace[0],[a.trace[t][0],c.keys])
      const b={...r,trace:[...a.trace.slice(0,t),...r.trace]}
      verify(b,'actual',j+1)
      assert.deepEqual(b.trace[t+1][0].next,a.trace[t+1][0].next)
      assert.equal(b.trace[t+1][0].current,a.trace[t+1][0].current)
    }
    for(const [j,[d,m]] of logs.entries()){
      assert.deepEqual((kept??single).trace[1+j][1],m.keys)
      if(!m.changed)assert.deepEqual(m.keys,d.inputs)
    }
    report.triggered++
  }
  report.starts++
}
console.log(JSON.stringify({games:report.starts,changes:report.triggered,locks:report.actual+report.wide,keys:report.keys,shifts}))

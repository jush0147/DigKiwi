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
  const [choice,data]=JSON.parse(read(name+'.json.gz'))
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
    const L=choice.pair.D+1,word=data.word
    const plans=[[choice.good[0]],choice.other,choice.good]
    if(Object.hasOwn(choice.book,word))plans.push([...choice.good,...choice.book[word]])
    assert.equal(data.arms.length,plans.length)
    const games=data.arms.map((other,j)=>{
      assert.deepEqual(other.trace[0][0],a.trace[t][0])
      assert.deepEqual(other.trace.slice(0,plans[j].length).map(r=>r[1]),plans[j])
      const b={...other,trace:[...a.trace.slice(0,t),...other.trace]}
      verify(b,'actual',j+1)
      return b
    })
    const [one,neg,pos,follow]=games
    for(const b of games)assert.deepEqual(b.trace[t+1][0],one.trace[t+1][0])
    const [u,v]=[pos,neg].map(b=>b.trace[t+L][0])
    const header=o=>({...o,rows:o.rows.slice(0,o.garbage_rows)})
    assert.deepEqual(header(u),header(v))
    const area=o=>o.rows.slice(o.garbage_rows).reduce((s,x)=>s+x.toString(2).split('1').length-1,0)
    assert.equal(area(u),area(v))
    assert.notDeepEqual(u.rows,v.rows)
    assert.equal(u.next.slice(5-L,2).join(''),word)
    if(follow)assert.deepEqual(follow.trace[t+L][0],u)
    report.triggered++
  }else assert.equal(data,null)
  report.starts++
}
console.log(JSON.stringify({games:report.starts,changes:report.triggered,locks:report.actual+report.wide,keys:report.keys,shifts}))

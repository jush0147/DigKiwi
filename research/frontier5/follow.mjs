import {run,stream,report,read,seeds} from '../option_value/replay.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {cells} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
const shifts=[]
for(const [i,seed] of seeds.entries()){
  const id=String(i).padStart(2,'0')
  const [choice,other]=JSON.parse(read(id+'.json.gz'))
  if(!choice)continue
  report.starts++
  report.triggered++
  const tape=read(id+'.jsonl.gz').split('\n').map(s=>JSON.parse(s))
  assert.equal(tape.pop().seed,seed)
  const group=JSON.parse(gunzipSync(readFileSync(process.argv[3]+'/'+id+'.json.gz')))
  const s=stream()
  const wide=tape.slice(choice.t,choice.t+25).map(r=>[r.observation,r.decision.inputs])
  for(const [j,g] of group[0][1].entries()){
    const free=j?other.trace.slice(0,25):wide
    assert.deepEqual(g.trace[0],free[0])
    assert.deepEqual(g.trace[1][0],free[1][0])
    run('actual',g,s,null,(o,t)=>{
      const [y,x]=rules.minos[o.current].spawn
      const p={piece:o.current,r:0,y,x}
      assert(cells(p).some(([r,c])=>r===19 && (o.rows[r]>>c&1)))
      p.y++
      assert(cells(p).every(([r,c])=>r>=20||!(o.rows[r]>>c&1)))
      shifts.push([i,0,j,t])
      return p
    })
    run('wide',{trace:free,pieces:choice.t+25,status:'limit',
      remaining:(j?other.trace[25][0]:tape[choice.t+25].observation).remaining},s)
  }
}
console.log(JSON.stringify({pairs:report.triggered,free:report.wide,forced:report.actual,keys:report.keys,shifts}))

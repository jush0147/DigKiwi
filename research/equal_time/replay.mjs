// Check that all arms share the correct crossed streams, even when the
// garbage is exposed at different times. Check reuse of public decisions.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {run,report,read} from '../option_value/replay.mjs'
import {cells} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
const design=JSON.parse(readFileSync(process.argv[3]+'/plans.json'))
const shifts=[]
let repeated=0, n=0, locks=0
for (const [i,d] of design.entries()){
  const matrix=JSON.parse(read(String(i).padStart(3,'0')+'.json.gz'))
  assert.equal(matrix.length,9)
  const pieces=[new Map(),new Map(),new Map()]
  const holes=[new Map(),new Map(),new Map()]
  const actions=new Map()
  const starts=matrix[0][0].trace[0][0]
  for(const [cell,group] of matrix.entries()){
    assert.equal(group.length,d.plans.length)
    const stream={q:pieces[Math.floor(cell/3)],h:holes[cell%3]}
    for(const [index,game] of group.entries()){
      assert.deepEqual(game.trace[0][0],starts)
      assert.deepEqual(game.trace.slice(0,d.plans[index].length).map(p=>p[1]),d.plans[index])
      run('actual',game,stream,null,(o,j)=>{
        const [y,x]=rules.minos[o.current].spawn
        const p={piece:o.current,r:0,y,x}
        assert(cells(p).some(([r,c])=>r===19 && (o.rows[r]>>c&1)))
        p.y++
        assert(cells(p).every(([r,c])=>r>=20||!(o.rows[r]>>c&1)))
        shifts.push([i,cell,index,j])
        return p
      })
      n++
      for(const [j,[o,keys]] of game.trace.entries()){
        locks++
        if(j<d.plans[index].length)continue
        const name=JSON.stringify(o)
        if(actions.has(name)){
          assert.deepEqual(actions.get(name),keys)
          repeated++
        }
        actions.set(name,keys)
      }
    }
  }
}
assert.equal(locks,report.actual)
console.log(JSON.stringify({paths:n,locks,keys:report.keys,shifts,repeated}))

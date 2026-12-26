// Use the original movement checks with one common stream per four trajectories.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {run,stream,report,read,seeds} from './replay.mjs'
import {cells} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
const dst=process.argv[3]
const shifts=[]
for(const [i,seed] of seeds.entries()){
  const id=String(i).padStart(2,'0')
  const ev=JSON.parse(read(id+'.json.gz'))
  if(ev.t===null)continue
  const extra=JSON.parse(gunzipSync(readFileSync(dst+'/'+id+'.json.gz')))
  assert.equal(extra.length,12)
  for(const [j,[ix,arms]] of extra.entries()){
    const s=stream()
    const [n,pair]=ev.worlds[j+1]
    assert.equal(ix,n)
    for(const orig of pair)run('probe',orig,s)
    for(const [k,a] of arms.entries())if(a){
      assert.deepEqual(a.trace[0],pair[k].trace[0])
      // The visible deployment checker intentionally abstains on a shifted
      // spawn. Audit this offline extension with a separate rule and replay
      // it again with the pinned independent simulator in shifted.py.
      run('actual',a,s,null,(o,step)=>{
        const [y,x]=rules.minos[o.current].spawn
        const p={piece:o.current,r:0,y,x}
        assert(cells(p).some(([r,c])=>r===19 && (o.rows[r]>>c&1)))
        p.y++
        assert(cells(p).every(([r,c])=>r>=20||!(o.rows[r]>>c&1)))
        shifts.push([i,ix,k,step])
        return p
      })
      report.triggered++
    }
  }
  report.starts++
}
console.log(JSON.stringify({games:report.starts,forced:report.triggered,forced_locks:report.actual,original_locks:report.probe,total_keys:report.keys,shifts}))

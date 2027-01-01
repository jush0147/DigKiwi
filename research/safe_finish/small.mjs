// Post-hoc cost diagnostic. Same enumeration kernel, no hypothetical
// draws used by the route. Only verify at most one nondig in six locks.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {performance} from 'node:perf_hooks'
import {eligible} from './public.mjs'
import {search,choose} from './finish.mjs'
import {compile} from './buttons.mjs'
import assert from 'node:assert/strict'
const measured=process.argv.includes('--time')
for(let i=0;i<160;i++){
  const file='blind/'+String(i).padStart(2,'0')+'.jsonl.gz'
  const tr=gunzipSync(readFileSync(file)).toString().trim().split('\n').map(JSON.parse)
  tr.pop()
  let n=0,nodes=0,ms=0,action=null
  for(const {observation:o,decision:d}of tr){
    if(!eligible(o,d)||o.remaining>6)continue
    const start=performance.now()
    const L=Math.min(6,o.remaining+1,240-o.locked)
    const r=search(o,d,L,120000)
    n++
    nodes+=r.stats.nodes
    assert(!r.stats.cut)
    const p=choose(r,r.limitDone)
    if(p){
      assert(p.full)
      const {keys,height}=compile(o,p.bag[0],p.plan[0],new Map())
      assert(height<=15)
      action={t:o.locked,keys}
    }
    ms+=performance.now()-start
    if(action)break
  }
  const record={i,n,nodes,action}
  if(measured)record.ms=ms
  console.log(JSON.stringify(record))
}

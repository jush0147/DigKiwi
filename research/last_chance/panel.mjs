// No policy queries. Every physically fitting dig for each piece type.
import {forms,types} from '../last_source/solver.mjs'
import {lines} from '../separate/archive.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import assert from 'node:assert/strict'
for(let i=0;i<64;i++){
  for(const {observation:o,decision:d} of lines('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz')){
    if(!o)continue
    const g=o.garbage_rows,h=Math.log2(o.rows[g-1]^1023),cap=o.rows.slice(g)
    while(cap.at(-1)===0)cap.pop()
    const tests=[]
    for (const p of types) for(const f of forms[p]){
      if(f.rows[0]!==1<<h||f.rows.some((r,j)=>j&&(r&cap[j-1])))continue
      assert(spawn(cap,g,h,p))
      const dist=distance(cap,g,h,f,-1,true)
      tests.push([p,f.r,f.x,Number.isFinite(dist)?dist:null])
    }
    const sources=[...new Set([o.current,o.hold??o.next[0]])]
    console.log(JSON.stringify([i,o.locked,g,h,cap,sources,tests]))
  }
}

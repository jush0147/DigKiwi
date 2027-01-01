import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {search,losses} from './decide.mjs'
const wide=gunzipSync(readFileSync('../hold_order/blind/wide.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const targets=JSON.parse(readFileSync('../hold_order/results/margin.json')).rows
for(const key of new Set(targets.map(v=>v.i+'-'+v.t))){
  const [i,t]=key.split('-').map(Number)
  const o=wide[i][t].observation
  const x=performance.now(),f=search(o,'full'),y=performance.now(),g=search(o,'exact'),z=performance.now()
  assert.deepEqual(f.scores,g.scores)
  const d=targets.filter(v=>v.i===i&&v.t===t).map(v=>{
    const {start,lock,keep,best}=losses(f,g.first,v.h)
    assert.equal(start,v.expanded)
    assert.equal(best,v.full)
    return [v.h,start,...lock,keep,best]
  })
  console.log(JSON.stringify({i,t,scores:f.scores,ms:[y-x,z-y],f:f.log,g:g.log,d}))
}

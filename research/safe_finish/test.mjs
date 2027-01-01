// Development only, on #431.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {evaluate} from './evaluate.mjs'
const rows=gunzipSync(readFileSync('../lost_chances/blind/wide.jsonl.gz')).toString().trim().split('\n')
for(const i of [24,61,69,95]){
  const tr=JSON.parse(rows[i])
  tr.pop()
  const items=evaluate(tr)
  for(const r of items)for(const p of r.certs)console.log(i,r.t,p.h,p.full,p.total,p.actual,p.keys.length,Math.round(r.ms))
}

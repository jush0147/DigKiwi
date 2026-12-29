import {find} from './rule.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
const src='../visible_cost/blind'
for(let i=0;i<64;i++){
  const raw=gunzipSync(readFileSync(src+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(l=>JSON.parse(l))
  raw.pop()
  for(const {observation:o,decision:w} of raw)for(const d of [2,3,4]){
    const t=performance.now()
    const v=find(o,w,d)
    const ms=performance.now()-t
    if(ms>=70&&!v)console.error(i,d,ms)
    if(v)console.log(JSON.stringify({i,d,t:o.locked,r:o.remaining,p:v.n/v.W.length,ms,buried:v.pos.s[0]-v.neg.s[0]}))
  }
}

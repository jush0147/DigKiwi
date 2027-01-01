import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {ask,eligible} from './evaluate.mjs'
for(let i=0;i<16;i++){
  const s=String(i).padStart(2,'0')
  const tr=gunzipSync(readFileSync('../safe_finish/blind/'+s+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  for(const {observation:o}of tr){
    if(!o||!eligible(o))continue
    const a=ask(o,true,true),b=ask(o,true,false)
    const stats=[a.stats,b.stats],times=[a.ms,b.ms]
    for(const r of [a,b]){delete r.stats;delete r.ms}
    assert.deepEqual(a,b)
    console.log(JSON.stringify({i,t:o.locked,pairs:a.pairs,stats,times}))
  }
}

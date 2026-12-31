import {query,group,world,supports,decode} from './search.mjs'
import {gunzipSync} from 'node:zlib'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
for(let i=0;i<+process.argv[2];i++){
 const data=gunzipSync(readFileSync('../late_branch/blind/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
 data.pop()
 for(const {observation:o}of data){
   const m=7-o.locked%7
   if(!o.hold||o.garbage_rows<5+m||m<2||m>+process.argv[3])continue
   const s=performance.now()
   const {hits,z,nodes,pool}=query(o)
   const t=performance.now()
   const b=query(o,true)
   const u=performance.now()
   const sync=(hits,mode)=>[...group(hits,x=>x.end)].filter(([e,v])=>supports(v,z,mode?z.first[e[0]]:z.full)).map(([e])=>e).sort()
   const ends=sync(hits,false)
   assert.deepEqual(ends,sync(b.hits,true))
   console.log([i,o.locked,pool,hits.length,b.hits.length,nodes,b.nodes,Math.round(t-s),Math.round(u-t),+supports(hits,z),ends.length,+supports(hits.filter(v=>v.clean),z),sync(hits.filter(v=>v.clean),false).length].join(' '))
 }
}

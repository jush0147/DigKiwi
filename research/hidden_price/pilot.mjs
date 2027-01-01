import {enumerate} from './routes.mjs'
import {backup} from './backup.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
for(let i=0;i<Number(process.argv[2]);i++){
  const s=String(i).padStart(2,'0')
  const tr=gunzipSync(readFileSync('../safe_finish/blind/'+s+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  for(const {observation:o}of tr){
    if(!o||o.remaining<10||o.garbage_rows>5)continue
    const start=performance.now()
    const res=enumerate(o)
    const {frontier:f,head}=backup(res)
    const clash=[...head].filter(([k,p])=>p.points.length>1)
    console.log(JSON.stringify({i,t:o.locked,g:o.garbage_rows,f,n:head.size,clash,...res.stats,ms:performance.now()-start}))
  }
}

import {search,choose} from './finish.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {performance} from 'node:perf_hooks'
const rows=gunzipSync(readFileSync('../lost_chances/blind/wide.jsonl.gz')).toString().trim().split('\n')
for(const [i,line]of rows.slice(0,Number(process.argv[2])).entries()){
  const tr=JSON.parse(line),end=tr.pop()
  for(const {observation:o,decision:d}of tr){
    const t=o.locked,g=o.remaining
    if(g!==o.garbage_rows||g>8||g<3||d.action!=='play')continue
    const start=performance.now()
    const result=search(o,d,Math.min(8,g+3),Number(process.argv[3]))
    const {bag,ref,inc,paths,stats,limitDone,complete}=result
    const opts=[]
    for(let h=g;h<=limitDone;h++){
      const p=choose(result,h)
      if(!p)continue
      const word=tr[t+2].observation.next.slice(-2).join('')
      const j=bag.indexOf(word)
      const n=p.plan[j]?.length??h+1
      opts.push({h,full:p.full,base:p.base.join(''),cost:p.plan.map(v=>v?.length??h+1).join(''),word,total:p.total,gain:Math.min(tr.length-t,h+1)-n})
    }
    console.log(JSON.stringify({i,t,g,n:tr.length-t,limitDone,complete,count:paths.size,opts,...stats,ms:performance.now()-start}))
  }
}

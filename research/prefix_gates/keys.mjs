// Convert frozen public placement policies to actual keys. The dummy
// garbage stream and preview fillers never supply a target.
import {decode,types} from './routes.mjs'
import {perms} from '../hold_order/search.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const read=k=>gunzipSync(readFileSync('blind/'+k+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const wide=read('wide')
for(const [i,windows] of read('measure').entries())for(const v of windows){
  if(i%4!==Number(process.argv[2]))continue
  const o=wide[i][v.t].observation
  const words=perms(v.pool)
  for(const [h,r] of Object.entries(v.choices)){
    const keys={},seen=new Map()
    for(const [name,scenarios] of Object.entries(r.scripts)){
      keys[name]=scenarios.map((group,j)=>group.map((route,l)=>{
        const word=words[j]+types[l],k=word+'_'+route.path.join()
        if(!seen.has(k)){
          const {steps}=replay(o,word,route.path.map(decode),false)
          assert(steps&&steps.length===route.path.length&&steps.every(s=>s.keys.length<=40))
          seen.set(k,steps.map(v=>v.keys))
        }
        return seen.get(k)
      }))
    }
    console.log(JSON.stringify({i,t:v.t,h,keys}))
  }
}

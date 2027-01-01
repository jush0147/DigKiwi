// Convert the two forced orders into one policy for all six tails.
// Also keep a witness for the stronger task whenever one is available.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {query,decode,group} from './search.mjs'
import {replay} from '../attainable/motion.mjs'
const read=k=>gunzipSync(readFileSync('blind/'+k+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const games=read('wide')
function find(a,z,h){
  // The hardest orders start in h. A successful pair must use the
  // same first two placements. Prefer a common six-lock stem.
  for(const n of [6,2]){
    for(const b of group(a,v=>v.path.slice(0,n).join()).values()){
      if((b.reduce((k,v)=>k|v.mask,0)&z.first[h])!==z.first[h])continue
      const rows=z.words.flatMap((w,i)=>w[0]===h?[b.find(v=>v.mask&(1<<i))]:[])
      assert(rows.length===2)
      return [n,rows]
    }
  }
  throw Error('No pair')
}
for(const [i,windows]of read('measure').entries())for(const v of windows){
  if(v.m!==3)continue
  const o=games[i][v.t].observation
  for(const h of v.scores[0].holds){
    if(o.next.slice(-4).includes(h)||v.scores[0].common.includes(h))continue
    const {hits,z}=query(o,true)
    const clean=v.scores[1].holds.includes(h)
    const [stem,pair]=find(hits.filter(r=>r.r===h&&(!clean||r.clean)),z,h)
    const representatives=z.words.filter(w=>w[0]===h)
    const answers=pair.map((r,id)=>{
      const path=r.path.map(decode)
      const keys={}
      for(const w of z.words){
        if(w.replace(h,'')!==representatives[id].slice(1))continue
        const {steps}=replay(o,w,path,false)
        assert(steps.length===9&&steps.every(s=>s.keys.length<=40))
        keys[w]=steps.map(s=>s.keys)
      }
      return {word:representatives[id],path,end:r.end,clean:r.clean,keys}
    })
    assert(answers[0].end!==answers[1].end)
    console.log(JSON.stringify({i,t:v.t,h,clean,stem,answers}))
  }
}

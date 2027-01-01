// Post-trial. Exact minimum number of terminal boards for a fixed
// in-tail Hold with four unseen pieces (six representative orders).
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {group,query,decode} from './search.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const read=k=>gunzipSync(readFileSync('blind/'+k+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const games=read('wide')

// Within a public history group the third placement must agree.
// After that, only one letter remains unobserved. Its identity is known.
function choices(hits,words){
  const by=group(hits,p=>words[p.j][1])
  if(by.size!==3)return null
  const blocks=[]
  for(const a of by.values()){
    const row=[]
    for(const r of group(a,p=>p.path[2]).values()){
      if(r.some(v=>v.j!==r[0].j))row.push(r)
    }
    if(!row.length)return null
    blocks.push(row)
  }
  return blocks
}
function cover(rows){
  // A representative row for every (endpoint, order), then every
  // coverage mask. No independence assumption about the first 3 moves.
  const states=new Map()
  for(const a of rows){
    if(!states.has(a.end))states.set(a.end,Array(6).fill(null))
    states.get(a.end)[a.j]=a
  }
  const masks=new Map()
  for(const scripts of states.values()){
    const m=scripts.reduce((v,a,j)=>a?v|(1<<j):v,0)
    masks.set(m,scripts)
  }
  const paths=[[]]
  for(let i=0;i<63;i++)if(paths[i]){
    for(const [m,x]of masks){
      const j=i|m
      if(!paths[j]||paths[j].length>paths[i].length+1)paths[j]=paths[i].concat([x])
    }
  }
  assert(paths[63])
  return Array.from({length:6},(_,j)=>paths[63].find(x=>x[j])[j])
}
const width=a=>new Set(a.map(v=>v.end)).size
function solve(hits,z,h){
  const words=z.words.filter(w=>w[0]===h)
  const rows=hits.filter(a=>a.r===h).map(a=>{
    assert((a.mask&(a.mask-1))===0)
    const j=words.indexOf(z.words[Math.log2(a.mask)])
    assert(j>=0)
    return {...a,j}
  })
  const oracle=width(cover(rows))
  let best=null,triples=0
  for(const a of group(rows,x=>x.path.slice(0,2).join()).values()){
    const opt=choices(a,words)
    if(!opt)continue
    for(const b of opt[0])for(const c of opt[1])for(const d of opt[2]){
      triples++
      const sol=cover([...b,...c,...d])
      if(!best||width(sol)<width(best))best=sol
    }
  }
  assert(best&&width(best)>=oracle)
  return {words,best,oracle,triples}
}
for(const [i,windows]of read('measure').entries())for(const v of windows){
  if(v.m!==4||!v.scores[0].holds)continue
  const o=games[i][v.t].observation
  const {hits,z,pool}=query(o,true)
  for(const [j,score]of v.scores.entries())for(const h of score.holds){
    if(!pool.includes(h))continue
    const {words,best,oracle,triples}=solve(j?hits.filter(a=>a.clean):hits,z,h)
    const answers=best.map((r,k)=>{
      const path=r.path.map(decode)
      const keys={}
      for(const actual of z.words)if(actual.replace(h,'')===words[k].slice(1)){
        const {steps}=replay(o,actual,path,false)
        assert(steps.length===10&&steps.every(s=>s.keys.length<=40))
        keys[actual]=steps.map(s=>s.keys)
      }
      return {word:words[k],path,end:r.end,keys}
    })
    console.log(JSON.stringify({i,t:v.t,h,clean:j,oracle,minimum:width(best),triples,answers}))
  }
}

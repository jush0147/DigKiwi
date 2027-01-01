// Explore every tie in each fixed-target conflict, separately for
// slot one and all four slots. A mask is a set of (order, new letter).
import {engine,types,decode} from './routes.mjs'
import {group} from '../hold_order/search.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
const read=k=>gunzipSync(readFileSync('blind/'+k+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const wide=read('wide')
const count=n=>n.toString(2).replaceAll('0','').length
function retain(a){
  const s=new Set()
  let m=-1
  for(const v of a){
    const n=count(v)
    if(n>m){m=n;s.clear()}
    if(n===m)s.add(v)
  }
  return [...s]
}
function masks(e,rows,words,t){
  if(!rows.length)return []
  if(t===3){
    const j=words[0]
    assert.equal(words.length,1)
    const choices=[]
    for(const p of group(rows,r=>r.path[3]*32768+r.path[4]).values()){
      let digits=0
      for(const r of p){
        const v=e.extra(r)
        for(let l=0;l<7;l++)if(v[l])digits|=1<<l
      }
      choices.push(BigInt(digits)<<BigInt(7*j))
    }
    return retain(choices)
  }
  const options=[]
  for(const a of group(rows,r=>r.path[t]).values()){
    let accum=[0n]
    for(const subset of group(words,w=>e.z.words[w][t]).values()){
      const m=subset.reduce((v,w)=>v|1<<w,0)
      const values=masks(e,a.filter(r=>r.mask&m),subset,t+1)
      if(!values.length){accum=[];break}
      accum=accum.flatMap(x=>values.map(y=>x|y))
    }
    for(const v of accum)options.push(v)
  }
  return retain(options)
}
function conflict(e,h,r){
  const worlds=e.z.words.flatMap(w=>[...types].map(c=>w+c))
  const set=n=>worlds.filter((_,j)=>n&(1n<<BigInt(j)))
  const all=e.z.words.map((_,j)=>j)
  const first=[],full=[]
  const roots=[]
  for(const [key,rows]of group(e.rows[h],v=>v.path[0])){
    const a=masks(e,rows.filter(x=>x.k===1),all,0),b=masks(e,rows,all,0)
    if(!b.length)continue
    assert(a.length)
    first.push(...a);full.push(...b)
    const [t,rot,x,y]=decode(key)
    roots.push({type:types[t],rot,x,y,base:count(a[0]),full:count(b[0])})
  }
  const a=retain(first),b=retain(full)
  assert(count(a[0])===r.start&&count(b[0])===r.best)
  let min=Infinity,example
  for(const x of a)for(const y of b){
    const lost=count(x&~y)
    if(lost<min){
      min=lost
      example={lost:set(x&~y),added:set(y&~x),retained:set(x&y)}
    }
  }
  return {h,base:r.start,keep:r.keep,full:r.best,baseMasks:a.length,fullMasks:b.length,min,roots,example}
}
for(const [i,windows]of read('measure').entries())for(const v of windows){
  const bad=Object.entries(v.choices).filter(([h,r])=>r.keep<r.best)
  if(!bad.length)continue
  const o=wide[i][v.t].observation
  const e=engine(o)
  e.start(false)
  console.log(JSON.stringify({i,t:v.t,observation:o,details:bad.map(([h,r])=>conflict(e,h,r))}))
}

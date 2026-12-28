// Post hoc direct check of the held-out full-cap counterexample.
// X is known to be O from the bag. Y is public after two placements.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
const raw=JSON.parse(gunzipSync(readFileSync(new URL('blind/11.jsonl.gz',import.meta.url))).toString().split('\n')[97]).observation
const X='O',q=raw.current+raw.next.join('')+X
assert.equal(q,'LJITZSO')
const cols=[...'0123456789'].map(Number)
const old=raw.rows.slice(0,5).reverse().map(r=>Math.log2(1023^r))
assert.deepEqual(old,[7,1,4,8,5])
const group=(arr,key)=>{
  const by={}
  for(const v of arr)(by[key(v)]??=[]).push(v)
  return Object.values(by)
}
const arms=['6/1/0/0','0/1/7/-1']
const all=[]
function walk(a,g,d,u,path,r){
  const t=path.length
  if(d===5&&r===null){
    for(const x of cols)if(x!==5)walk(a,g,d,u,path,x)
    return
  }
  if(d===6){
    assert.equal(t,7)
    const next={}
    for(const y of types)if(spawn(a,g,0,y)){
      for(const p of new Set([y,u]))for(const f of forms[p]){
        const s=Math.log2(f.rows[0])
        if(!Number.isInteger(s)||s===r||!place(a,g,s,f,-1))continue
        if(distance(a,g,s,f,-1,false)+Number(p!==y)<=40)next[y]=(next[y]||0)|1<<s
      }
    }
    all.push({r,path,end:[a,g,u],next})
    return
  }
  const h=old[d]??r,cur=q[t]
  if(!spawn(a,g,h,cur))return
  for(const p of new Set([cur,u])){
    if(!spawn(a,g,h,p))continue
    for(const f of forms[p])for(let i=-1;i<=(d===t?a.length:-1);i++){
      if(i<0&&f.rows[0]!==1<<h)continue
      const k=[types.indexOf(p),f.r,f.x,i].join('/')
      if(!t&&!arms.includes(k))continue
      const b=place(a,g,h,f,i)
      if(!b||distance(a,g,h,f,i,false)+Number(p!==cur)>40)continue
      const dd=d+(i<0)
      walk(...b,dd,p===cur?u:cur,[...path,[k,Math.min(2,dd+b[1]-5)]],r)
    }
  }
}
walk([892],5,0,raw.hold,[],null)
const worlds=[...types].flatMap(y=>cols.filter(r=>r!==5).flatMap(r=>cols.filter(s=>s!==r).map(s=>({y,r,s}))))
const ids=list=>list.map(a=>a.y+a.r+a.s).sort()
function choices(v,path){return path.path[0][0]===v}
function cover(path,w){return !!(path.next[w.y]>>w.s&1)}
function search(paths,t,w,mode){
  if(!paths.length)return []
  assert.equal(new Set(paths.map(p=>p.path[t-1][1])).size,1)
  let n=paths[0].path[t-1][1]
  if(mode==='both'||mode==='R')n=Math.max(n,mode==='both'?2:1)
  if(mode==='delay')n=Math.min(n,Math.max(0,t-3))
  if(t===7)return w.filter(x=>paths.some(p=>p.r===x.r&&cover(p,x)))
  return group(w,x=>(t>=2?x.y:'-')+(n>=1?x.r:'-')+(n>=2?x.s:'-')).flatMap(part=>{
    const after=paths.filter(p=>!n||p.r===part[0].r)
    const branches=group(after,p=>p.path[t][0])
    return branches.map(a=>search(a,t+1,part,mode)).reduce((a,b)=>a.length>=b.length?a:b,[])
  })
}
const data=arms.map(k=>{
  const p=all.filter(v=>choices(k,v))
  const ends=[...new Set(p.map(z=>JSON.stringify([z.r,z.end])))].sort()
  const possible=worlds.filter(x=>p.some(z=>z.r===x.r&&cover(z,x)))
  const counts={}
  for(const mode of ['natural','R','both','delay'])counts[mode]=ids(search(p,1,worlds,mode))
  return {k,ends,paths:p.length,possible:ids(possible),counts}
})
assert.deepEqual(data[0].ends,data[1].ends)
assert.deepEqual(data[0].possible,data[1].possible)
assert.deepEqual(data.map(x=>x.counts.natural.length),[30,20])
writeFileSync(process.argv[2]+'/check11.json',JSON.stringify({raw,all,data})+'\n')
for(const z of data)console.log(z.k,z.paths,z.ends.length,Object.values(z.counts).map(x=>x.length))

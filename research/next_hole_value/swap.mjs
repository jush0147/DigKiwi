// Compare every successful post-swap placement suffix, including every
// nonminimal preparation and every final landing. No shared supply masks.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,place,open,distance} from '../first_split/engine.mjs'

const file=name=>new URL('evidence/'+name,import.meta.url)
const sample=gunzipSync(readFileSync(file('queries.jsonl.gz'))).toString().trim().split('\n').map(JSON.parse)
  .find(v=>v.ref.join('/')==='13/20/821/')
const {obs}=sample
const O='1/0/5/0',J='5/1/7/-1'
const newHoles=[0,1,3,4,5,6,7,8,9]
const stats={states:0,bfs:0}
const reach=new Map()
function* moves(a,g,h,hold,cur,free){
  if(!spawn(a,g,h,cur))return
  for(const p of new Set([cur,hold])){
    if(!spawn(a,g,h,p))continue
    for(let y=-1;y<=(free?a.length:-1);y++)for(const f of forms[p]){
      if(y<0&&f.rows[0]!==1<<h)continue
      const v=place(a,g,h,f,y)
      if(!v)continue
      function ok(){
        if(open(a,g,f,y))return true
        const id=[g,h,p,f.r,f.x,y,...a].join('/')
        if(!reach.has(id)){
          stats.bfs++
          reach.set(id,distance(a,g,h,f,y,false))
        }
        return reach.get(id)+Number(p!==cur)<=40
      }
      yield {key:[types.indexOf(p),f.r,f.x,y].join('/'),a:v[0],g:v[1],
             hold:p===cur?hold:cur,dig:Number(y<0),ok}
    }
  }
}
function after(order){
  const {a,g,held,ready,h}=obs
  const steps=[{a,g,hold:held,remaining:h}]
  for(const [i,key] of order.entries()){
    const v=steps.at(-1)
    const b=[...moves(v.a,v.g,+v.remaining[0],v.hold,ready[i],true)].find(r=>r.key===key)
    assert(b.ok())
    steps.push({a:b.a,g:b.g,hold:b.hold,remaining:v.remaining.slice(b.dig)})
  }
  return steps
}

const left=after([O,J]),right=after([J,O])
for(const [l,r] of [[left.at(-1),8],[right.at(-1),4]]){
  assert.deepEqual(l,{a:[3],g:r,hold:'S',remaining:'8932'})
}
function all(g0,word){
  const source=word.length===2?obs.ready.slice(2)+word:word
  function node(a,g,hold,h,i,first){
    stats.states++
    if(!h.length)return [{path:[],z:null,reveal:first}]
    const routes=[]
    for(const r of moves(a,g,+h[0],hold,source[i],6-i>h.length+1)){
      const tail=h.slice(r.dig)
      const when=first??(r.g>tail.length?i+1:null)
      const children=node(r.a,r.g,r.hold,tail,i+1,when)
      if(!children.length||!r.ok())continue
      for(const v of children){
        if(v.z===null){
          v.z=[]
          for(const z of newHoles){
            for(const follow of finish(r.a,r.g,r.hold,z,i+1))v.z.push([z,...follow])
          }
        }
        routes.push({path:[r.key,...v.path],z:v.z,reveal:v.reveal})
      }
    }
    return routes
  }
  function finish(a,g,hold,z,i){
    const out=[]
    for(const r of moves(a,g,z,hold,source[i],i<5)){
      const children=r.dig?[[]]:finish(r.a,r.g,r.hold,z,i+1)
      if(!children.length||!r.ok())continue
      for(const rest of children)out.push([r.key,...rest])
    }
    return out
  }
  return node([3],g0,'S','8932',0,g0>4?0:null)
}
function covers(routes){
  const at=new Map()
  for(const r of routes){
    assert(r.reveal!==null)
    const path=r.path.slice(0,r.reveal).join(' ')
    if(!at.has(path))at.set(path,new Set())
    for(const [z] of r.z)at.get(path).add(z)
  }
  return [...at].map(([k,s])=>[k,[...s].sort().join('')]).sort((a,b)=>b[1].length-a[1].length)
}
const pairs=[]
let early=0,later=0,old=0,extra=0
for(const x of obs.last)for(const y of obs.last)if(x!==y){
  const xy=x+y,A=all(8,xy),B=all(4,xy)
  assert.deepEqual(A.map(r=>[r.path,r.z]),B.map(r=>[r.path,r.z]))
  const a=covers(A),b=covers(B)
  old+=A.length
  extra+=A.reduce((n,r)=>n+r.z.length,0)
  early+=a[0][1].length
  later+=b[0][1].length
  pairs.push({xy,early:a[0][1],later:b[0][1],groups:b,routes:B})
}
assert.equal(early,44)
assert.equal(later,33)
const raw=JSON.stringify({left,right,old,extra,early,later,pairs})+'\n'
const dest=file('swap.json.gz')
if(process.argv.includes('--save'))writeFileSync(dest,gzipSync(raw),{flag:'wx'})
else assert(gunzipSync(readFileSync(dest)).toString()===raw)
console.log({old,extra,early,later,...stats})


if(process.argv.includes('--all')){
  const lines=[]
  function permute(q,tail){
    if(q.length<6){
      for(const p of tail)permute(q+p,tail.replace(p,''))
      return
    }
    const a=all(8,q),b=all(4,q)
    const equal=JSON.stringify(a.map(r=>[r.path,r.z]))===JSON.stringify(b.map(r=>[r.path,r.z]))
    function report(routes){
      const groups=covers(routes)
      const sets=[...new Set(groups.map(v=>v[1]))]
      const union=[...new Set(sets.join(''))].sort().join('')
      return [routes.length,routes.reduce((n,r)=>n+r.z.length,0),union,sets]
    }
    lines.push([q,equal,report(a),report(b)])
    if(lines.length%500===0)console.log('Orders',lines.length)
  }
  permute('',types)
  assert.equal(lines.length,5040)
  const series=lines.map(r=>JSON.stringify(r)+'\n').join('')
  const file2=file('all-orders.jsonl.gz')
  if(process.argv.includes('--save-all'))writeFileSync(file2,gzipSync(series),{flag:'wx'})
  else assert(gunzipSync(readFileSync(file2)).toString()===series)
  console.log('Differences',lines.filter(v=>!v[1]).length,stats)
}

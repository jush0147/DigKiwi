import assert from 'node:assert/strict'
import {drawings} from '../last_source/geometry.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance} from '../first_split/engine.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'

const dirs=[...'0123456789'].map(Number)
const src=new URL('../exit_map/blind/85.jsonl.gz',import.meta.url)
const raw=JSON.parse(gunzipSync(readFileSync(src)).toString().split('\n')[45]).observation
const out=process.argv[2]
const first={L:'6/3/4/-1',O:'1/0/0/1'}
const common={L:'1/0/0/0',O:'6/3/4/-1'}
const words=[...'IOZL'].flatMap(x=>[...'IOZL'].filter(y=>y!==x).map(y=>x+y))
const R=dirs.filter(r=>r!==3)
const cache=new Map()
function* moves(a,g,h,cur,held,free){
  if(!spawn(a,g,h,cur))return
  for(const p of new Set([cur,held])){
    if(!spawn(a,g,h,p))continue
    for(const rows of drawings[p]){
      const f=forms[p].find(f=>f.rows.join('.')===rows.join('.'))
      heights:for(let y=-1;y<=(free?a.length:-1);y++){
        if(y<0&&rows[0]!==1<<h)continue
        const b=a.slice()
        let supported=y<0
        for(let j=y<0?1:0;j<rows.length;j++){
          const r=y+j
          if(rows[j]&a[r])continue heights
          if(rows[j]&(r?a[r-1]:1023^1<<h))supported=true
          b[r]|=rows[j]
        }
        if(!supported||y+g+rows.length>20)continue
        const c=b.filter(x=>x!==1023)
        const m=y<0?Math.max(3,g-1):c.length<b.length?g:9
        if(c.length+m>20)continue
        const k=[types.indexOf(p),f.r,f.x,y].join('/')
        const id=[k,g,h,...a].join('.')
        if(!cache.has(id))cache.set(id,distance(a,g,h,f,y,false))
        if(cache.get(id)+Number(p!==cur)>40)continue
        yield {k,dig:y===-1,s:[c,m,p===cur?held:cur]}
      }
    }
  }
}

const count=m=>m.toString(2).split('1').length-1
const uniq=a=>[...new Set(a)]
function physical(arm){
  const records=[]
  const queue=raw.current+raw.next.join(''),old=[5,7,9,6,3]
  function walk([a,g,u],path,d,xy,r){
    const i=path.length
    if(i===6&&xy===null){
      for(const w of words)walk([a,g,u],path,d,w,r)
      return
    }
    if(d===5&&r===null){
      for(const v of R)walk([a,g,u],path,d,xy,v)
      return
    }
    if(d===6){
      assert.equal(i,7)
      assert.equal(path[1],common[arm])
      const next={}
      for(const s of dirs)if(s!==r){
        const options=[...moves(a,g,s,xy[1],u,false)]
        if(options.length)next[s]=options.map(v=>v.k)
      }
      records.push({xy,r,path:path.slice(2),end:[a,g,u],next})
      return
    }
    if(i>=7)return
    for(const z of moves(a,g,d<5?old[d]:r,(queue+(xy||''))[i],u,i===d)){
      if(!i&&z.k!==first[arm])continue
      walk(z.s,[...path,z.k],d+Number(z.dig),xy,r)
    }
  }
  walk([raw.rows.slice(5).filter(Boolean),5,raw.hold],[],0,null,null)
  return records
}
const both=['L','O'].map(physical)
assert.deepEqual(...both)
const rows=both[0]
const encode=a=>a.map(z=>JSON.stringify(z)+'\n').join('')
writeFileSync(out+'/routes.gz',gzipSync(encode(rows)))
const covers=[]
for(const xy of words){
  const block=rows.filter(z=>z.xy===xy)
  const prefix=uniq(block.map(v=>v.path.slice(0,2).join(' ')))
  const mask=pack=>pack.reduce((m,q)=>Object.keys(q.next).reduce((s,k)=>s|1<<k,m),0)
  for(const p of prefix){
    const a=block.filter(z=>z.path.slice(0,2).join(' ')===p)
    const D=R.map(r=>{
      const options=a.filter(v=>v.r===r)
      const steps=uniq(options.map(v=>v.path[2]))
      const m=mask(options)
      const t=Math.max(0,...steps.map(k=>count(mask(options.filter(v=>v.path[2]===k)))))
      return {r,reachable:!!options.length,m,t}
    })
    covers.push({xy,p,D})
  }
}
writeFileSync(out+'/covers.jsonl',encode(covers))
console.log('routes',rows.length,cache.size,'pre',covers.length)
for(const xy of words){
  const a=covers.filter(z=>z.xy===xy)
  console.log(xy,...a.map(z=>[z.p,z.D.filter(x=>x.reachable).length,z.D.reduce((s,r)=>s+count(r.m),0),z.D.reduce((s,r)=>s+r.t,0)].join(' ')))
}

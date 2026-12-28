// Two-sided checks for examples of each possible strict drop.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gzipSync,gunzipSync} from 'node:zlib'
import {drawings,access} from '../last_source/geometry.mjs'
import {complete} from './routes.mjs'
import {types} from '../last_source/solver.mjs'
import {search} from './search.mjs'

const file=name=>new URL('evidence/'+name,import.meta.url)
const jobs=readFileSync(file('jobs.jsonl'),'utf8').trim().split('\n').map(JSON.parse)
const size=m=>m.toString(2).replaceAll('0','').length
const bit=p=>1<<types.indexOf(p)
const mask=s=>[...s].reduce((v,p)=>v|bit(p),0)
function upper(o){
  const memo=new Map(),motion=new Map(),H=[...o.h].map(Number)
  let visits=0
  function* moves(a,h,cur,held,free){
    const floor=1023^(1<<h)
    for(const p of new Set([cur,held]))for(const f of drawings[p]){
      heights:for(let y=-1;y<=(free?a.length:-1);y++){
        if(y===-1&&f[0]!==1<<h)continue
        const b=a.slice()
        let supported=y<0
        for(let j=0;j<f.length;j++){
          const r=y+j
          if(r<0)continue
          if(a[r]&f[j])continue heights
          if((r?a[r-1]:floor)&f[j])supported=true
          b[r]|=f[j]
        }
        if(!supported)continue
        function reachable(){
          const key=[h,p,y,f.join('.'),...a].join('/')
          if(!motion.has(key))motion.set(key,access(a,h,p,y,f))
          return motion.get(key)
        }
        yield {b:b.filter(row=>row!==1023),held:p===cur?held:cur,dig:Number(y<0),reachable}
      }
    }
  }
  function visit(a,d,i,held){
    visits++
    if(d===H.length)return [mask(o.last),...Array(6-i).fill(o.last.length)]
    const key=[i,d,held,...a].join('/')
    if(memo.has(key))return memo.get(key)
    const v=Array(7-i).fill(0)
    if(i===6){
      assert.equal(d,H.length-1)
      for(const x of o.last)for(const m of moves(a,H[d],x,held,false)){
        if(m.reachable()){v[0]|=bit(x);break}
      }
    }else{
      for(const m of moves(a,H[d],o.ready[i],held,7-i>H.length-d)){
        const sub=visit(m.b,d+m.dig,i+1,m.held)
        if(!sub[0]||!m.reachable())continue
        v[0]|=sub[0]
        v[1]=Math.max(v[1],size(sub[0]))
        for(let c=2;c<v.length;c++)v[c]=Math.max(v[c],sub[c-1])
      }
    }
    memo.set(key,v)
    return v
  }
  const [union,...rest]=visit(o.a,0,0,o.held)
  return {values:[size(union),...rest],union,visits,states:memo.size,tests:motion.size}
}
function lower(obs,values){
  const {witnesses}=search(obs,{method:'audit',proof:true})
  const paths=[],cache=new Map()
  const byLength=values.map((v,c)=>{
    const sets=new Map()
    for(const w of witnesses){
      const prefix=w.path.slice(0,c).join(' ')
      const group=sets.get(prefix)||{letters:0,lines:[]}
      group.letters|=w.mask
      group.lines.push(w)
      sets.set(prefix,group)
    }
    const best=[...sets.values()].sort((a,b)=>size(b.letters)-size(a.letters))[0]
    assert.equal(size(best.letters),v)
    const ids=[...obs.last].filter(x=>best.letters&bit(x)).map(x=>{
      const {path}=best.lines.find(w=>w.mask&bit(x))
      const id=x+' '+path.join(' ')
      if(!cache.has(id)){
        const line=complete(obs,path,x)
        assert(line)
        cache.set(id,paths.length)
        paths.push(line)
      }
      return cache.get(id)
    })
    for(const id of ids)assert.deepEqual(paths[id].steps.slice(0,c),paths[ids[0]].steps.slice(0,c))
    return ids
  })
  return {byLength,paths}
}
const output=[]
for(const id of [0,1621,889,1314,161,128,604,605,1446,1447]){
  const {obs,values}=jobs[id]
  const up=upper(obs)
  console.log(id,values.join(''),up.values.join(''),up.visits,up.tests)
  assert.deepEqual(up.values,values)
  const low=lower(obs,values)
  assert.equal(mask(low.byLength[0].map(j=>low.paths[j].x)),up.union)
  output.push({id,obs,up,...low})
}
const body=output.map(x=>JSON.stringify(x)+'\n').join('')
const path=file('proofs.jsonl.gz')
if(process.argv[2]==='--save')writeFileSync(path,gzipSync(body),{flag:'wx'})
else assert.equal(gunzipSync(readFileSync(path)).toString(),body)
console.log('Replayed',output.reduce((n,r)=>n+r.paths.length,0),'routes')

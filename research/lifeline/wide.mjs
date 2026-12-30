// Query only where at least one unseen extension can still win by the deadline.
// Extra future letters can affect Wide even when they cannot be locked.
import {query} from '../return_path/query.mjs'
import {readFileSync} from 'node:fs'
import {types} from '../last_source/solver.mjs'
import {action} from './cases.mjs'
import {plan,predict,afterHold,spawn,move} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'
function step(o,keys,x){
  const a=afterHold(o,keys[0]==='Hold')
  const b=predict(o,keys.reduce((p,k)=>move(o,p,k),spawn(o.rows,o.current)))
  assert(!b.refill)
  return {locked:b.locked,current:o.next[0],next:[...o.next.slice(1),x],hold:a.hold,
          rows:b.expected,remaining:b.remaining,garbage_rows:b.garbage_rows}
}
function solve(v,force){
  const {o,problem:p}=v
  const m=p.pool.length
  const suffix=p.L-1-m
  assert(p.u+1===m&&suffix>=0&&suffix<=7)
  const repeats=Array.from({length:suffix},(_,i)=>7-i).reduce((a,b)=>a*b,1)
  const words=p.bag.map(w=>w+[...p.pool].find(x=>!w.includes(x)))
  const possible=(r,t)=>r.ids.filter(i=>p.list[i].steps.length>t)
  let layer=[{s:o,prefix:'',ids:p.list.map((_,i)=>i),left:p.pool,n:repeats*words.length}]
  const data=[],curve=[],won={}
  for(let t=0;t<p.L&&layer.length;t++){
    const replies=[]
    if(t||!force){
      for(let j=0;j<layer.length;j+=1024)
        replies.push(...query(process.argv[2],layer.slice(j,j+1024).map(r=>r.s)))
    }
    let good=0
    const next=[]
    for(const [j,r]of layer.entries()){
      let keys
      if(t||!force){
        const w=replies[j]
        plan(r.s,w)
        keys=w.inputs
      }else keys=v.scripts[force][0].keys[0]
      const a=action(r.s,keys)
      data.push([r.prefix,keys])
      const ids=possible(r,t).filter(i=>p.list[i].steps[t].join('/')===a)
      if(!ids.length)continue
      if(t===p.L-1||ids.some(i=>p.list[i].steps.length===t+1)){
        assert(step(r.s,keys,null).remaining===0)
        won[r.prefix.slice(0,m)]=(won[r.prefix.slice(0,m)]??0)+r.n
        continue
      }
      const left=r.left||types
      for(const x of left){
        const prefix=r.prefix+x
        const matches=i=>p.list[i].indices.some(k=>words[k].startsWith(prefix.slice(0,m)))
        const valid=prefix.length<=m?ids.filter(matches):ids
        if(!valid.length)continue
        const n=r.n/left.length
        assert(Number.isInteger(n))
        next.push({s:step(r.s,keys,x),prefix,ids:valid,left:left.replace(x,''),n})
      }
    }
    // This counts words admitting a hindsight completion after each prefix.
    for(const r of next){
      const covered=new Set(r.ids.flatMap(i=>p.list[i].indices).filter(k=>words[k].startsWith(r.prefix.slice(0,m))))
      good+=r.prefix.length>=m?r.n:repeats*covered.size
    }
    const wins=Object.values(won).reduce((a,b)=>a+b,0)
    curve.push([t+1,layer.length,good+wins])
    console.error(v.name,v.t,force,t+1,layer.length,(good+wins)/repeats)
    layer=next
  }
  return {name:v.name,t:v.t,force,repeats,curve,won,data}
}
const all=JSON.parse(readFileSync('results/cases.json'))
const base=all[0]
const jobs=[[base,null],[base,base.first[1][0]],[all.find(v=>v.name==='Flux'),null]]
const out=jobs.map(([v,f])=>solve(v,f))
console.log(JSON.stringify(out))

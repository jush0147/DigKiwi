// Bounded exhaustive searches on the actual cap. No stochastic inputs.
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance,open} from '../first_split/engine.mjs'
import {normalize} from '../exit_map/price.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'

const pop=Array.from({length:1024},(_,v)=>v.toString(2).split('1').length-1)
const mass=a=>a.reduce((s,x)=>s+pop[x],0)
const single=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
function matrix(o){
  const a=o.rows.slice(o.garbage_rows)
  while(a.at(-1)===0)a.pop()
  const H=o.rows.slice(0,o.garbage_rows).reverse().map(x=>Math.log2(1023^x))
  let pool=types
  const q=[o.current,...o.next]
  assert(o.hold&&q.length===6)
  for(let j=0;j<6;j++){
    assert(pool.includes(q[j]))
    pool=pool.replace(q[j],'')
    if((o.locked+j+2)%7===0)pool=types
  }
  return {a,g:H.length,H,q,r:o.hold,pool,rem:o.remaining}
}
function lock(a,g,h,f,y,remaining){
  const start=y===-1?1:0
  if(y+f.rows.length+g>20)return
  let supported=y===-1
  for(let i=start;i<f.rows.length;i++){
    const z=y+i,m=f.rows[i]
    if(m&a[z])return
    if(m&(z?a[z-1]:1023^(1<<h)))supported=true
  }
  if(!supported)return
  let b=a.slice(),clear=false
  for(let i=start;i<f.rows.length;i++){
    const z=y+i
    b[z]|=f.rows[i]
    if(b[z]===1023)clear=true
  }
  if(clear)b=b.filter(x=>x!==1023)
  const height=Math.min(y===-1?Math.max(3,g-1):clear?g:9,remaining-start)
  if(height+b.length<=20)return [b,height]
}
const id=step=>step.join('/')
const cut=Symbol('budget')
// Exactly D digs by L locks. Stop at the target unless extension is requested.
// Collect and replay only survivors. The loose mode even permits teleportation.
function enumerate(z,D,L,{loose=false,only=null,all=false,extension=false,budget=60000}={}){
  const {H,q,rem}=z
  const stack=[],found=[]
  let nodes=0,checks=0
  function win(a,g,r,d){
    if(extension&&mass(a)>mass(z.a))return false
    if(!loose)for(const e of stack){
      if(e.ok===undefined){
        checks++
        e.ok=open(e.a,e.g,e.f,e.y)||distance(e.a,e.g,e.h,e.f,e.y,false)+e.swap<=40
      }
      if(!e.ok)return false
    }
    found.push({a,g,r,d,route:stack.map(e=>e.step)})
    return !all
  }
  function visit(a,g,r,t,d){
    if(++nodes>budget)throw cut
    if(t===L||(!extension&&d===D))return d>=D&&win(a,g,r,d)
    const h=H[d],cur=q[t],spare=L-t-(D-d)
    if(!loose&&!spawn(a,g,h,cur))return false
    let need=0
    for(let i=0;a[i]>>h&1;i++)need+=10-pop[a[i]]
    if(d<D&&need>4*spare)return false
    for(const p of cur===r?[cur]:[cur,r]){
      if(!loose&&!spawn(a,g,h,p))continue
      const swap=Number(p!==cur)
      for(let y=-1;y<=(spare?a.length:-1);y++){
        if(y===-1&&h===undefined)continue
        if(d<D&&need&&spare===1&&y>0)break
        for(const f of y===-1?single[p][h]:forms[p]){
          if(d<D&&need&&spare===1&&y===0&&(f.rows[0]^a[0])!==1023)continue
          if(!t&&only&&id([types.indexOf(p),f.r,f.x,y])!==only)continue
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          stack.push({a,g,h,f,y,swap,step:[types.indexOf(p),f.r,f.x,y]})
          const done=visit(...b,swap?cur:r,t+1,d+Number(y===-1))
          stack.pop()
          if(done)return true
        }
      }
    }
    return false
  }
  try{visit(z.a,z.g,z.r,0,0)}
  catch(e){if(e!==cut)throw e;return {timeout:true,nodes,checks}}
  return {found,nodes,checks}
}
function witness(o,route,word=""){
  const {steps}=replay(o,word,route,false)
  assert(steps&&steps.every(s=>s.keys.length<=40))
  return steps.map(s=>s.keys)
}
function group(z,w,D,L){
  if(enumerate(z,D,L,{only:w,loose:true}).found?.length!==0)return []
  if(L>D&&enumerate(z,D,L-1,{loose:true}).found?.length!==0)return []
  const {found}=enumerate(z,D,L,{all:true})
  if(!found)return []
  const groups=new Map()
  for(const v of found){
    const key=id(v.route[0])
    if(!groups.has(key))groups.set(key,new Map())
    const m=groups.get(key)
    const state=[v.g,v.r,...v.a].join()
    if(!m.has(state))m.set(state,v)
  }
  return [...groups.values()].map(m=>[...m.values()]).filter(V=>V.length>=2)
}
export {matrix,lock,mass,id,normalize,enumerate,witness,group}

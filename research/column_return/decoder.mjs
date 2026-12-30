// The decoder receives only the two endpoints. In particular there is no
// first landing or second Wide reply in its input.
import {types,forms} from '../last_source/solver.mjs'
import {lock,mass} from '../exit_control/paths.mjs'
import {spawn} from '../first_split/engine.mjs'
import {key,legal,id} from '../return_path/paths.mjs'
import assert from 'node:assert/strict'

function counts(rows){
  const v=Array(10).fill(0)
  for(const r of rows)for(let i=0;i<10;i++)v[i]+=r>>i&1
  return v
}
const table=new Map()
const V=Object.values(forms).flat().map(f=>[f,counts(f.rows)])
for(const [f,a]of V)for(const [g,b]of V){
  const k=[f.p,g.p].sort().join('')+a.map((x,i)=>x+b[i]).join('')
  if(!table.has(k))table.set(k,[])
  table.get(k).push([f,g])
}
assert.equal(table.size,10072)
assert.equal(Math.max(...[...table.values()].map(x=>x.length)),10)

function casts(z,target){
  const {a,r,d}=target
  const pieces=[z.r,z.q[0],z.q[1]]
  if(!pieces.includes(r)||d<0||d>2)return []
  pieces.splice(pieces.indexOf(r),1)
  const c=(mass(z.a)+8-d-mass(a))/10
  if(!Number.isInteger(c)||c<0)return []
  const add=counts(a),sub=counts(z.a)
  for(let j=0;j<d;j++)add[z.H[j]]++
  const demand=add.map((v,i)=>v-sub[i]+c)
  if(demand.some(x=>x<0||x>8))return []
  return table.get(pieces.sort().join('')+demand.join(''))??[]
}

function *tryLock(z,s,f,goal){
  const cur=z.q[s.t],h=z.H[s.d]
  if(f.p!==cur&&f.p!==s.r)return
  if(!spawn(s.a,s.g,h,cur)||!spawn(s.a,s.g,h,f.p))return
  const spare=2-s.t-(goal-s.d)
  for(let y=s.d===goal?0:-1;y<=(spare?s.a.length:-1);y++){
    if(y<0&&f.rows[0]!==1<<h)continue
    const pair=lock(s.a,s.g,h,f,y,z.rem-s.d)
    if(!pair)continue
    yield {a:pair[0],g:pair[1],d:s.d+Number(y<0),r:f.p===cur?s.r:cur,t:s.t+1,
           step:[types.indexOf(f.p),f.r,f.x,y],f}
  }
}

const route=(a,b)=>id(a.step)+' '+id(b.step)
export function decode(z,target){
  const root={...z,d:0,t:0}
  const wanted=key(target),choices=casts(z,target),paths=[]
  let tested=0
  for(const [f,g]of choices)for(const a of tryLock(z,root,f,target.d)){
    for(const b of tryLock(z,a,g,target.d)){
      tested++
      if(key(b)!==wanted||!legal(z,root,a)||!legal(z,a,b))continue
      paths.push(route(a,b))
    }
  }
  return {projected:choices.length,tested,paths:paths.sort()}
}
export {route}

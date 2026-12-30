// Retrospective fixed end targets. Geometry pruning uses the whole
// remaining column budget. Movement uses only visible game pieces.
import {flux} from './archive.mjs'
import {matrix,lock,mass} from '../exit_control/paths.mjs'
import {legal,key} from '../return_path/paths.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {spawn} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const counts=a=>Array.from({length:10},(_,x)=>a.reduce((n,v)=>n+(v>>x&1),0))
const cost=new Map(Object.values(forms).flat().map(f=>[f,counts(f.rows)]))
export function solve(o,goal,mode,loose){
  const z=matrix(o),k=goal.locked-o.locked,D=z.rem-goal.remaining,target=matrix(goal)
  const clears=(mass(z.a)+4*k-D-mass(target.a))/10
  const change=counts(target.a)
  const V=counts(z.a).map((n,i)=>change[i]-n+clears)
  for(let i=0;i<D;i++)V[z.H[i]]++
  assert(V.every(v=>Number.isInteger(v)&&v>=0))
  const end=key({...target,d:D})
  let checks=0
  const visited=new Set(),memo=new Map()
  // Ignore height and motion here. The list contains every possible
  // next pose with a feasible projected suffix and the required last Hold.
  function abstract(t,r,d,v){
    const tag=[t,r,d,...v].join('/')
    if(memo.has(tag))return memo.get(tag)
    const ways=[]
    if(t===k){
      if(r===target.r&&d===D&&v.every(n=>n===0))ways.push(true)
    }else if((mode==='any'||t!==2||d>=1)&&D-d<=k-t){
      const cur=z.q[t]
      for(const p of new Set([cur,r])){
        const hold=p===cur?r:cur
        for(const f of forms[p]){
          const use=cost.get(f)
          if(use.some((n,i)=>n>v[i]))continue
          const left=v.map((n,i)=>n-use[i])
          for(const dig of [1,0]){
            if(dig&&(d===D||f.rows[0]!==1<<z.H[d]))continue
            if(abstract(t+1,hold,d+dig,left).length)ways.push({f,left,hold,dig})
          }
        }
      }
    }
    memo.set(tag,ways)
    return ways
  }
  function walk(s,v){
    if(mode!=='any'&&s.t===2&&(s.d===0||mode==='clean'&&mass(s.a)>mass(z.a)))return
    if(s.t===k)return key(s)===end?[]:undefined
    const id=s.t+'@'+key(s)
    if(visited.has(id))return
    visited.add(id)
    const h=z.H[s.d]
    if(!loose&&!spawn(s.a,s.g,h,z.q[s.t]))return
    for(const {f,left,hold,dig}of abstract(s.t,s.r,s.d,v)){
      if(!loose&&!spawn(s.a,s.g,h,f.p))continue
      for(let y=dig?-1:0;y<=(dig?-1:s.a.length);y++){
        const b=lock(s.a,s.g,h,f,y,z.rem-s.d)
        if(!b)continue
        checks++
        const step=[types.indexOf(f.p),f.r,f.x,y]
        if(!loose&&!legal(z,s,{step,f}))continue
        const path=walk({a:b[0],g:b[1],d:s.d+dig,r:hold,t:s.t+1},left)
        if(path)return [step,...path]
      }
    }
  }
  const route=walk({...z,t:0,d:0},V)
  const report={k,D,clears,V,abstract:memo.size,states:visited.size,checks,ok:!!route}
  if(route&&!loose){
    const {steps}=replay(o,'',route,false)
    assert(steps.every(v=>v.keys.length<=40))
    assert.deepEqual(steps.at(-1).cap,target.a)
    assert.equal(steps.reduce((n,v)=>n+v.digs,0),D)
    report.steps=steps
  }
  return report
}
if(import.meta.filename===process.argv[1]){
const out=[]
for(const [mode,turns]of [['clean',[88,100,114,133]],['dig',[88,133]]])for(const t of turns){
  const o=flux[t].observation
  for(let k=2;k<=6;k++){
    const goal=flux[t+k].observation
    const loose=solve(o,goal,mode,true),exact=solve(o,goal,mode,false)
    assert(!exact.ok||loose.ok)
    assert(solve(o,goal,'any',false).ok)
    out.push({t,mode,loose,exact})
  }
}
console.log(JSON.stringify(out,null,2))
}

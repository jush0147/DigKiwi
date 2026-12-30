// Exact test at the six-preparation lower bound. The left four cells
// consume the only O. At most one cell can be placed above the old rows.
import {matrix,lock} from '../exit_control/paths.mjs'
import {legal} from '../return_path/paths.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {replay} from '../attainable/motion.mjs'
import {spawn} from '../first_split/engine.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const {o,gate,data}=JSON.parse(readFileSync('results/split.json'))
const z=matrix(o),out={}
const size=v=>v.toString(2).split('1').length-1
function find(xy){
  const world={...z,q:[...z.q,...xy]}
  const seen=new Set()
  function walk(a,g,r,t,n){
    if(t===8)return n===0?[]:undefined
    const k=[g,r,t,n,...a].join('/')
    if(seen.has(k))return
    seen.add(k)
    const h=z.H[1],cur=world.q[t]
    if(!spawn(a,g,h,cur))return
    for(const p of new Set([cur,r])){
      if(!spawn(a,g,h,p))continue
      for(const f of forms[p]){
        if(p==='O'?f.x!==0:f.x<3)continue
        for(let y=0;y<n;y++){
          const b=lock(a,g,h,f,y,z.rem-1)
          if(!b)continue
          let deleted=0
          for(let i=0;i<f.rows.length;i++)if((a[y+i]|f.rows[i])===1023)deleted++
          const m=n-deleted
          if(b[0].slice(m).reduce((u,v)=>u+size(v),0)>1)continue
          const step=[types.indexOf(p),f.r,f.x,y]
          if(!legal(world,{a,g,r,t,d:1},{f,step}))continue
          const q=walk(...b,p===cur?r:cur,t+1,m)
          if(q)return [step,...q]
        }
      }
    }
  }
  const path=walk(gate[1].cap,8,'S',2,3)
  if(!path)return {checked:seen.size}
  const route=[[0,1,2,0],[4,1,6,-1],...path]
  const {steps}=replay(o,xy,route,false)
  assert(steps.length===8&&steps.every(s=>s.keys.length<=40))
  assert.deepEqual(steps.slice(0,2),gate)
  assert.equal(steps.at(-1).cap.reduce((u,v)=>u+size(v),0),1)
  return {checked:seen.size,steps}
}
for(const [xy,v]of Object.entries(data)){
  assert.equal(!!v.ordered.answer,xy.includes('O'))
  out[xy]=xy.includes('O')?find(xy):{excluded:'O'}
}
console.log(JSON.stringify(out))

// The policy accepts only the public state at the decision, the proposed
// Wide move and the progress over the preceding three locks.
import {matrix,lock,normalize} from '../exit_control/paths.mjs'
import {replay} from '../attainable/motion.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance} from '../lifeline/floor.mjs'
import {bound} from '../shortfall/quick.mjs'
import assert from 'node:assert/strict'
const dig=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
export function known(o,D,limit,first=null,gravity=false){
  if(D>limit)return null
  assert(limit<=6&&D<=o.garbage_rows&&D>0)
  const {a:A,q,r:R,g:G,H,rem}=matrix(o)
  const path=[]
  function dfs(a,g,r,t,d){
    if(d===D)return true
    const h=H[d],cur=q[t],room=limit-t-(D-d)
    if(bound({a,h:1<<h})>room||!spawn(a,g,h,cur))return false
    for(const p of cur===r?[cur]:[cur,r]){
      if(!spawn(a,g,h,p))continue
      for(let y=-1;y<=(room?a.length:-1);y++){
        if(y>0&&room===1&&(a[0]>>h&1))break
        for(const f of y===-1?dig[p][h]:forms[p]){
          if(y===0&&room===1&&(a[0]>>h&1)&&(a[0]^f.rows[0])!==1023)continue
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          const v=[types.indexOf(p),f.r,f.x,y]
          if(!t&&first!==null&&v.join('/')!==first)continue
          path.push(v)
          if(dfs(b[0],b[1],cur===p?r:cur,t+1,d+Number(y===-1))&&
              distance(a,g,h,f,y,gravity)+Number(p!==cur)<=(gravity?1e6:40))return true
          path.length=t
        }
      }
    }
    return false
  }
  return dfs(A,G,R,0,0)?path:null
}
export function correct(o,d,D){
  if(D>6)return {status:0}
  const proposed=normalize(o,d)
  if(known(o,D,6,proposed))return {status:1}
  const route=known(o,D,6)
  if(!route)return {status:0}
  // Also reject a loss certificate if a unit-gravity continuation exists.
  if(known(o,D,6,proposed,true))return {status:2}
  const {steps}=replay(o,'',route,false)
  assert(steps&&steps.reduce((s,v)=>s+v.digs,0)===D)
  return {status:3,route,keys:steps.map(s=>s.keys)}
}

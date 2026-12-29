// Occupied Hold only. A landing is stored by canonical shape, left and bottom.
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {open,distance,spawn} from '../first_split/engine.mjs'
import {matrix,lock,normalize,id,enumerate,witness} from '../exit_control/paths.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'

const single=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
function *moves(z,s) {
  const {a,g,r,d}=s, cur=z.q[s.t],h=z.H[d]
  if(!spawn(a,g,h,cur))return
  for(const p of cur===r?[cur]:[cur,r]){
    if(!spawn(a,g,h,p))continue
    const b=types.indexOf(p)
    for(let y=-1;y<=a.length;y++)for(const f of (y<0?single[p][h]:forms[p])){
      const pair=lock(a,g,h,f,y,z.rem-d)
      if(!pair)continue
      yield {a:pair[0],g:pair[1],r:p===cur?r:cur,d:d+Number(y<0),t:s.t+1,step:[b,f.r,f.x,y],f}
    }
  }
}
function legal(z,s,v) {
  const y=v.step[3]
  return open(s.a,s.g,v.f,y)||distance(s.a,s.g,z.H[s.d],v.f,y,false)+Number(v.f.p!==z.q[s.t])<=40
}
const key=v=>[v.d,v.g,v.r,...v.a].join('/')
function begin(o,w) {
  if(!o.hold||o.garbage_rows<4||o.remaining<12||w.action!=='play')return
  const z=matrix(o)
  const root={...z,t:0,d:0}
  const wid=normalize(o,w)
  const first=[...moves(z,root)]
  const a=first.find(v=>id(v.step)===wid)
  if(!a||a.g+a.d>z.g||!legal(z,root,a))return
  const b=predict(o,plan(o,w))
  assert(!b.refill)
  const hold=afterHold(o,w.inputs[0]==='Hold').hold
  const obs=[...z.pool].map(x=>({current:o.next[0],hold,locked:b.locked,remaining:b.remaining,garbage_rows:b.garbage_rows,
                                  rows:b.expected,next:[...o.next.slice(1),x]}))
  return {z,root,a,first,obs}
}
// Map each distinct final state of Wide to a response from a given first move.
function returns(m,answers){
  const {z,root,a,first,obs}=m
  const targets=new Map()
  const list=[]
  const second=[...moves(z,a)]
  for(const [i,b] of answers.entries()){
    if(b.action!=='play')return
    const act=normalize(obs[i],b)
    const s=second.find(v=>id(v.step)===act)
    if(!s||!legal(z,a,s))return
    const k=key(s)
    if(!targets.has(k))targets.set(k,targets.size)
    list.push(targets.get(k))
  }
  const choices=[]
  for(const x of first){
    if(key(x)===key(a))continue
    const next=Array(targets.size).fill(null)
    let n=0
    for(const y of moves(z,x)){
      const j=targets.get(key(y))
      if(j===undefined||next[j]||!legal(z,x,y))continue
      next[j]=y.step
      if(++n===targets.size)break
    }
    if(n===targets.size&&legal(z,root,x))choices.push({x,paths:list.map(j=>next[j])})
  }
  return {choices,list,states:targets.size}
}
function goal(z,s,x,D,L){
  const u={a:s.a,g:s.g,r:s.r,q:[...z.q.slice(s.t),x],rem:z.rem-s.d,H:z.H.slice(s.d)}
  return enumerate(u,D-s.d,L-s.t,{budget:100000})
}
export {begin,returns,goal,key,moves,legal,witness,id}

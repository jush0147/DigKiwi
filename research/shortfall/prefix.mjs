// A lower bound on the number of ordinary cells to be filled BEFORE
// the next dig. Original rows can only stay in order or disappear.
import {forms,types} from '../last_source/solver.mjs'
import {moves,key} from '../return_path/paths.mjs'
import {open} from '../first_split/engine.mjs'
import {solver} from '../physical_sharing/reverse.mjs'
import assert from 'node:assert/strict'
const zero=Array.from({length:1024},(_,i)=>10-i.toString(2).split('1').length+1)
const probes=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===(1<<h)))]))
const rev=solver({reuse:24})

export function align(a,i,f,j,spend){
  if(j===f.length||i===a.length)return true
  if(!(a[i]&f[j])&&align(a,i+1,f,j+1,spend))return true
  return zero[a[i]]<=spend&&align(a,i+1,f,j,spend-zero[a[i]])
}

export function possible(s,z,spare){
  const h=z.H[s.d]
  for(let k=0;k<=spare;k++){
    for(const p of k?[s.r,...z.q.slice(s.t,s.t+k+1)]:[s.r,z.q[s.t]]){
      for(const f of probes[p][h])if(align(s.a,0,f.rows,1,k*4))return true
    }
  }
  return false
}
export function query(z,starts,k,D){
  const seen=new Set()
  let calls=0,excluded=0
  function visit(s){
    if(s.d>=D)return []
    const spare=k-s.t-D+s.d
    if(spare<0)return
    const tag=s.t+'@'+key(s)
    if(seen.has(tag))return
    seen.add(tag)
    calls++
    if(!possible(s,z,spare)){excluded++;return}
    for(const b of moves(z,s)){
      if(!spare&&b.d===s.d)continue // Hold moves follow current nondigs
      const y=b.step[3]
      if(!open(s.a,s.g,b.f,y)&&rev.query(s.a,s.g,z.H[s.d],b.f,y)+Number(b.f.p!==z.q[s.t])>40)continue
      const route=visit(b)
      if(route)return [b.step,...route]
    }
  }
  for(const s of starts){
    const h=visit(s)
    if(h)return {route:[...s.pair,...h],calls,excluded}
  }
  return {calls,excluded}
}
export function combined(z,starts){
  const first=starts.reduce((a,b)=>a.d>=b.d?a:b)
  const scores=[first.d]
  let route=first.pair,calls=0,excluded=0
  for(let k=3;k<=6;k++){
    const v=query(z,starts,k,scores.at(-1)+1)
    calls+=v.calls
    excluded+=v.excluded
    if(v.route)route=v.route
    scores.push(scores.at(-1)+Number(!!v.route))
  }
  assert(route.length<=6)
  return {scores,route,calls,excluded}
}

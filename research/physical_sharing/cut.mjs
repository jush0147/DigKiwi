// A necessary condition on additions to a board with a closed inaccessible
// target. Coordinates relative to the garbage. No line clear or refill.
import {compile,fits} from './reverse.mjs'
import assert from 'node:assert/strict'

const tables={},stride=64
export function cut(a,g,h,f){
  assert(f.rows[0]===1<<h&&g>=3&&g<=9)
  const {poses,goals}=(tables[f.p]??=compile(f.p))
  // The target is a dig. If a path ends with HD from above, SD would
  // also reach that grounded pose. No key limit in this relaxation.
  const R=new Set(goals.get(f).map(id=>poses[id]))
  for(const s of R){
    assert(fits(a,h,s))
    if(s.b+g>=19)return null // cannot certify spawn exclusion
    for(const e of s.pred)
      if(fits(a,h,e.s)&&!e.earlier.some(t=>fits(a,h,t)))R.add(e.s)
    if(!fits(a,h,poses[s.id-stride])){
      for(let i=s.id+stride;fits(a,h,poses[i]);i+=stride){
        if(poses[i].b+g>=19)return null
        R.add(poses[i])
      }
    }
  }
  // Record possible entries into R. No old legal edge can enter from
  // outside R, and adding cells can never create a new fitting pose.
  const turns=[],stops=[]
  for(const to of R){
    for(const {s,earlier,key} of to.pred){
      if(R.has(s)||!fits(a,h,s))continue
      const before=earlier.filter(t=>fits(a,h,t))
      assert(before.length)
      turns.push({from:s,to,key,before})
    }
    const under=poses[to.id-stride]
    if(!fits(a,h,under))continue
    const ray=[]
    for(let i=to.id+stride;fits(a,h,poses[i]);i+=stride){
      ray.push(poses[i])
      if(!R.has(poses[i])){
        stops.push({to,under,ray})
        break
      }
    }
  }
  function test(b){
    assert(a.every((v,i)=>(b[i]&v)===v)&&g+b.length<=20)
    // No motion search here. Only inspect the endpoints and blockers.
    const turn=turns.some(e=>fits(b,h,e.from)&&fits(b,h,e.to)&&
      e.before.every(t=>!fits(b,h,t)))
    const stop=stops.some(e=>fits(b,h,e.to)&&!fits(b,h,e.under)&&
      e.ray.every(t=>fits(b,h,t)))
    return Number(turn)+2*Number(stop)
  }
  return {test,R,turns,stops}
}

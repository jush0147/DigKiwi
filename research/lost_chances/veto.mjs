// Fixed deadline, at most six pieces left. Inspect the proposed placement
// before anyone has pressed a key. Neither a trace nor a hidden source
// is part of the interface.
import assert from 'node:assert/strict'
import {lock} from '../exit_control/paths.mjs'
import {normalize} from '../exit_map/price.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
export function inspect(o,deadline,target,proposal,geometry=false){
  const L=deadline-o.locked,D=o.remaining-target,G=o.garbage_rows
  assert(L>=1&&L<=6&&D>0&&D<=G&&o.hold)
  const stats={nodes:0,checks:0}
  if(D>L)return {stats,status:'dead'}
  assert(L-D<=2)
  const queue=[o.current,...o.next].slice(0,L)
  const holes=o.rows.slice(0,G).reverse().map(m=>Math.log2(m^1023))
  const cap=o.rows.slice(G)
  while(cap.at(-1)===0)cap.pop()
  const requested=proposal.action==='play'?normalize(o,proposal):''
  const route=[]
  function search(a,g,t,d,r,keep){
    stats.nodes++
    if(d===D){
      for(const s of route){
        if(!geometry&&s.ok===undefined){
          const {a,g,h,f,y,c}=s
          const taps=open(a,g,f,y)?12:distance(a,g,h,f,y,false)
          stats.checks++
          s.ok=spawn(a,g,h,c)&&spawn(a,g,h,f.p)&&taps+Number(c!==f.p)<=40
        }
        if(!geometry&&!s.ok)return null
      }
      return route.map(({f,y})=>[types.indexOf(f.p),f.r,f.x,y])
    }
    const h=holes[d],cur=queue[t],spare=L-t-(D-d)
    if(spare===0&&a[0]>>h&1)return null
    for(const p of cur===r?[cur]:[cur,r]){
      for(let y=-1;y<=(spare?a.length:-1);y++){
        for(const f of y<0?digs[p][h]:forms[p]){
          if(!t&&([types.indexOf(p),f.r,f.x,y].join('/')===requested)!==keep)continue
          const b=lock(a,g,h,f,y,o.remaining-d)
          if(!b)continue
          route.push({a,g,h,f,y,c:cur})
          const win=search(b[0],b[1],t+1,d+Number(y===-1),p===cur?r:cur,keep)
          route.pop()
          if(win)return win
        }
      }
    }
    return null
  }
  const path=search(cap,G,0,0,o.hold,true)
  if(path)return {stats,status:'live',path}
  const alt=search(cap,G,0,0,o.hold,false)
  return alt?{stats,status:'veto',path:alt}:{stats,status:'dead'}
}

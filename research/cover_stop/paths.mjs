// Diagnostic fork of #439. Track shortest finishes and the lower-mask classes.
// The remaining optimal decisions can condition on the exact S.
import {matrix,lock} from '../exit_control/paths.mjs'
import {open} from '../first_split/engine.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {words} from '../hidden_price/routes.mjs'
import assert from 'node:assert/strict'
const digs=Object.fromEntries([...types].map(c=>[c,Array.from({length:10},(_,i)=>forms[c].filter(f=>f.rows[0]===1<<i))]))
export function enumerate(o,keep=false){
  const {a,g:G,H,q,r,pool,rem}=matrix(o)
  const bag=words(pool,G-3)
  const path=[],memo=new Map()
  const pathsByState=new Map(),witnesses=[]
  let visits=0,paths=0
  function valid(m){
    if(m.ok!==undefined)return m.ok
    const {a,g,h,c,p,f,y}=m
    if(!spawn(a,g,h,c)||!spawn(a,g,h,p))return m.ok=false
    if(open(a,g,f,y))return m.ok=true
    const k=[g,h,p,f.r,f.x,y,...a].join()
    if(!memo.has(k))memo.set(k,distance(a,g,h,f,y,false))
    return m.ok=memo.get(k)+Number(p!==c)<=40
  }
  function save(w,R,S){
    if(!path.every(valid))return
    paths++
    const jR=path.findIndex(m=>m.reveals>0)
    const jS=path.findIndex(m=>m.reveals>1)
    const end=path.findIndex(m=>m.d===G+1)
    assert(jR>0&&jS>=jR&&end>jS)
    const stem=path.slice(0,end).map(x=>x.key)
    const key=[w,R,...stem].join()
    let z=pathsByState.get(key)
    if(!z){
      const prep=path[G].y>=0
      const {a,g,f,y}=path[G]
      const park=prep&&open(a,g,f,y)&&f.r===0&&(f.x===0||f.rows.some(row=>row&512))
      const clear=prep&&(path[G+1].a.length<Math.max(a.length,y+f.rows.length)
        ||path[G+2].a.length<Math.max(path[G+1].a.length,path[G+1].f.rows.length-1))
      z={stem,w,R,jR,jS,mask:0,early:0,prep,park,clear}
      pathsByState.set(key,z)
    }
    if(keep&&!(z.mask>>S&1))witnesses.push({w,R,S,stem:path.map(x=>x.key)})
    z.mask|=1<<S
    if(path.length===G+2)z.early|=1<<S
  }
  function visit(a,g,held,d,w,R,S){
    visits++
    const j=path.length
    if(d===G+2){for(const full of bag)if(full.startsWith(w))save(full,R,S);return}
    if(j>=6&&j===6+w.length){
      for(const c of new Set(bag.filter(b=>b.startsWith(w)).map(b=>b.at(w.length))))
        visit(a,g,held,d,w+c,R,S)
      return
    }
    if(d===G&&R===null){
      for(let i=0;i<10;i++)if(i!==H.at(-1))visit(a,g,held,d,w,i,S)
      return
    }
    if(d===G+1&&S===null){
      for(let i=0;i<10;i++)if(i!==R)visit(a,g,held,d,w,R,i)
      return
    }
    const h=d===G?R:d===G+1?S:H[d],c=j<6?q[j]:w[j-6]
    const free=j===d
    for(const p of new Set([c,held])){
      for(let y=-1;y<=(free?a.length:-1);y++){
        for(const f of y<0?digs[p][h]:forms[p]){
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          path.push({a,g,h,c,p,f,y,d,reveals:g+d-G,key:4096*types.indexOf(p)+512*f.r+32*f.x+y+1})
          visit(b[0],b[1],p===c?held:c,d+Number(y<0),w,R,S)
          path.pop()
        }
      }
    }
  }
  visit(a,G,r,0,'',null,null)
  return {items:[...pathsByState.values()],visits,paths,bag,last:H.at(-1),witnesses}
}

import {samples} from '../exit_fibers/source.mjs'
if(import.meta.filename===process.argv[1]){
  const one=process.argv.length>2
  for(let i=one?Number(process.argv[2]):0;i<(one?Number(process.argv[2])+1:128);i++){
    for(const o of samples(i,'blind')){
      if(one&&o.locked!==Number(process.argv[3]))continue
      const {items,paths,bag}=enumerate(o)
      if(one)console.log(JSON.stringify({o,i,items,bag}))
      else console.log(JSON.stringify({i,t:o.locked,items,paths}))
    }
  }
}

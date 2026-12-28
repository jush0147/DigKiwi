// Exact one-preparation local valuation with occupied Hold.
// This module receives only the public observation. No tape or seed.
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {spawn,place,open} from '../first_split/engine.mjs'
import {solver} from '../physical_sharing/reverse.mjs'

const ps=[...types],cols=Array.from({length:10},(_,i)=>i)
const digs=Object.fromEntries(ps.map(p=>[p,cols.map(h=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const ways=Object.fromEntries(ps.map(p=>[p,forms[p].filter(f=>count[f.rows[0]]===1)]))
const action=(f,y)=>[types.indexOf(f.p),f.r,f.x,y].join('/')
const offered=(cur,hold)=>cur===hold?[cur]:[cur,hold]
const full=1023
export function observation(o){
  const g=o.garbage_rows
  if(!o.hold||g<3||g>6||o.remaining<18)return null
  const ready=o.current+o.next.join('')
  let pool=types
  for(let j=0;j<6;j++){
    assert(pool.includes(ready[j]))
    pool=pool.replace(ready[j],'')
    if((o.locked+2+j)%7===0)pool=types
  }
  const a=o.rows.slice(g)
  while(a.at(-1)===0)a.pop()
  const h=o.rows.slice(0,g).reverse().map(v=>{
    const z=Math.log2(1023^v)
    assert(Number.isInteger(z))
    return z
  }).join('')
  assert(!/(.)\1/.test(h))
  return {a,g,h,ready,held:o.hold,last:pool}
}
export function normalize(o,d){
  const f=forms[d.piece].find(f=>f.x===d.column&&f.r===d.rotation)
  const n=d.piece==='O'?0:'ISZ'.includes(d.piece)?d.rotation%2:d.rotation
  return [types.indexOf(d.piece),f?.r??n,d.column,d.row-o.garbage_rows].join('/')
}
export function dimensions(o){
  const xs=o.g>=5?o.last:'-'
  return [...xs].map(x=>({x,ys:o.g<6?'-':o.last.replace(x,'')||types}))
}

export function price(o){
  const {a:cap,g:G,h,held,ready}=o,H=[...h].map(Number)
  const dims=dimensions(o),n=dims.length,m=dims[0].ys.length
  const allowed=full^(1<<H.at(-1))
  const stats={nodes:0,shorts:0,walks:0,exits:0}
  const {query}=solver({reuse:0})
  const path=[],pending=[],arms={}
  const terminal=new Map()
  function fits(a,g,h,f,y,swap){
    if(open(a,g,f,y))return true
    stats.walks++
    return query(a,g,h,f,y)+Number(swap)<=40
  }
  // Lazily validate every move of an old win, caching pass/fail per
  // physical prefix. Static search still checks support, height and spawn.
  function valid(){
    for(const t of pending){
      t.ok??=fits(...t.args)
      if(!t.ok)return false
    }
    return true
  }

  // Given one piece, return the mask of new holes it could dig
  // immediately. Compute both input budgets together.
  function exits(a,g,p){
    const id=[p,g,...a].join('.')
    if(terminal.has(id))return terminal.get(id)
    const e={cur:0,held:0}
    terminal.set(id,e)
    stats.exits++
    if(!spawn(a,g,0,p))return e
    for(const f of ways[p]){
      const b=f.rows[0],z=31-Math.clz32(b)
      if(!(b&allowed)||e.held&b||!place(a,g,z,f,-1))continue
      let len=1
      if(!open(a,g,f,-1)){
        stats.walks++
        len=query(a,g,z,f,-1)
      }
      if(len>40)continue
      e.cur|=b
      if(len<=39){
        e.held|=b
      }
    }
    return e
  }
  function immediate(a,g,hold,cur){
    // A spawn is above the garbage floor for all possible new holes.
    if(!spawn(a,g,0,cur))return 0
    const c=exits(a,g,cur),b=hold===cur?c:exits(a,g,hold)

    return c.cur|b.held
  }
  // One unused preparation is possible if every old move dug.
  function finish(a,g,hold,cur,next){
    let mask=immediate(a,g,hold,cur)
    if(next&&mask!==allowed&&spawn(a,g,0,cur)){
      for(const z of cols){
        if(!((allowed&~mask)>>z&1))continue
        tryMove:for(const p of offered(cur,hold)){
          if(!spawn(a,g,z,p))continue
          const saved=p===cur?hold:cur
          for(let y=0;y<=a.length;y++)for(const f of forms[p]){
            const b=place(a,g,z,f,y)
            if(!b)continue
            if(!(immediate(...b,saved,next)>>z&1))continue
            if(!fits(a,g,z,f,y,p!==cur))continue
            mask|=1<<z
            break tryMove
          }
        }
      }
    }
    return {mask}
  }

  // Partition old wins by the decisions made before each reveal.
  function record(a,g,hold,i,reveal,only){
    if(!valid())return
    stats.shorts++
    const k=path[0],b=path[1],id=path.slice(0,Math.max(2,reveal)).join(' ')
    const arm=arms[k]??={visible:reveal===1,table:dims.map(()=>new Map())}
    assert(arm.visible===(reveal===1))
    for(const [j,{x,ys}] of dims.entries()){
      if(only>=0&&only!==j)continue
      const choices=arm.table[j]
      if(!choices.has(b))choices.set(b,{late:Array(m).fill(0),byPrefix:new Map()})
      const {late,byPrefix}=choices.get(b)
      if(!byPrefix.has(id))byPrefix.set(id,Array(m).fill(0))
      const masks=byPrefix.get(id)
      for(let l=0;l<m;l++){
        const q=ready+x+ys[l]
        const {mask}=finish(a,g,hold,q[i],i===G?q[i+1]:null)
        masks[l]|=mask
        late[l]=Math.max(late[l],count[mask])
      }
    }
  }
  function walk(a,g,d,i,hold,reveal,only=-1){
    stats.nodes++
    if(d===G)return record(a,g,hold,i,reveal,only)
    const z=H[d],free=i===d,block=(a[0]>>z)&1
    if(block&&(!free||count[a[0]]<6))return
    for(let j=0;j<(i===6?n:1);j++){
      const cur=i===6?dims[j].x:ready[i]
      if(!spawn(a,g,z,cur))continue
      for(const p of offered(cur,hold)){
        if(p!==cur&&!spawn(a,g,z,p))continue
        for(let y=block?0:-1;y<=(free?(block?0:a.length):-1);y++){
          for(const f of y<0?digs[p][z]:forms[p]){
            if(block&&(a[0]^f.rows[0])!==full)continue
            const b=place(a,g,z,f,y)
            if(!b)continue
            const dd=d+Number(y<0)
            path.push(action(f,y))
            pending.push({args:[a,g,z,f,y,p!==cur]})
            walk(...b,dd,i+1,p===cur?hold:cur,reveal||(b[1]>G-dd?i+1:0),i===6?j:only)
            path.pop()
            pending.pop()
            if(pending.some(t=>t.ok===false))return
          }
        }
      }
    }
  }
  walk(cap,G,0,0,held,0)
  const menu={}
  const sum=a=>a.reduce((v,x)=>v+x,0)
  for(const [k,{visible,table}]of Object.entries(arms)){
    let short=0,score=0,delay=0,oracle=0
    for(const [j,choices]of table.entries()){
      if(!choices.size)continue
      short|=1<<j
      const all=Array(m).fill(0),known=Array(10).fill(0)
      let best=0,bestLate=0
      for(const {late,byPrefix}of choices.values()){
        const opt=Array(m).fill(0),any=Array(m).fill(0)
        for(const v of byPrefix.values())for(let l=0;l<m;l++){
          opt[l]=Math.max(opt[l],count[v[l]])
          any[l]|=v[l]
          all[l]|=v[l]
        }
        if(visible)for(const z of cols)
          known[z]=Math.max(known[z],sum(any.map(mask=>mask>>z&1)))
        best=Math.max(best,sum(opt))
        bestLate=Math.max(bestLate,sum(late))
      }
      score+=visible?sum(known):best
      delay+=bestLate
      oracle+=sum(all.map(v=>count[v]))
    }
    assert(delay<=score&&score<=oracle)
    menu[k]=[short,score,delay,oracle]
  }
  return {menu,unit:9*n*m,stats,arms}
}

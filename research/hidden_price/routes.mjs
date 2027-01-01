// Enumerate on the entire cap, using only the public state.
import assert from 'node:assert/strict'
import {matrix,lock} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {open} from '../first_split/engine.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {bound} from '../shortfall/quick.mjs'
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
export const weight=h=>h===0||h===9?1:2
export function words(pool,u){
  return !u?['']:[...pool].flatMap(c=>words(pool.replace(c,'')||types,u-1).map(w=>c+w))
}
function code(f,y){return types.indexOf(f.p)*4096+f.r*512+f.x*32+y+1}
export function decode(s){return [s>>12,(s>>9)&3,(s>>5)&15,(s&31)-1]}
function node(j,seen){return {j,seen,moves:new Map()}}
export function enumerate(o,keep=false,prune=true){
  const {a:A,g:G,q,H,r,pool,rem}=matrix(o)
  const L=G+3,U=L-6
  assert(rem>G&&U>=0&&U<=2&&r)
  const bag=words(pool,U),all=bag.map((_,i)=>i)
  const byX=[...pool].map(x=>all.filter(i=>bag[i][0]===x))
  const unit=(18-weight(H.at(-1)))*bag.length
  const path=[],memo=new Map(),root=node(0,false)
  const stats={visited:0,checks:0,leaves:0,entries:0,stems:0}
  function valid(s){
    if(s.ok!==undefined)return s.ok
    const {a,g,h,c,f,y}=s
    if(!spawn(a,g,h,c)||!spawn(a,g,h,f.p))return s.ok=false
    if(open(a,g,f,y))return s.ok=true
    const k=[g,h,code(f,y),...a].join()
    if(!memo.has(k)){
      stats.checks++
      memo.set(k,distance(a,g,h,f,y,false))
    }
    return s.ok=memo.get(k)+Number(c!==f.p)<=40
  }
  function leaf(show,ends){
    const n=Math.max(U,show)
    assert(show>=1&&n<path.length)
    let v=root
    for(let i=0;i<n;i++){
      const k=path[i].key
      if(!v.moves.has(k))v.moves.set(k,node(i+1,i+1>=show))
      v=v.moves.get(k)
    }
    if(!v.ends){
      stats.stems++
      v.ends=ends??new Map()
    }
    if(ends)assert(v.ends===ends)
    return v.ends
  }
  function save(R,set,show,ends){
    if(!path.every(valid))return
    stats.leaves++
    if(!ends||!ends.size)ends=leaf(show,ends)
    for(const i of set){
      const id=i*10+R
      if(!ends.has(id))stats.entries++
      if(!ends.has(id)||ends.get(id).length>path.length)
        ends.set(id,keep?path.map(s=>s.key):{length:path.length})
    }
  }
  function covered(ends,set,R,min){
    for(const i of set){
      const start=i*10
      if(R>=0){
        const p=ends.get(start+R)
        if(!p||p.length>min)return false
      }else{
        if(ends.size<9*set.length)return false
        for(let r=0;r<10;r++)if(r!==H[G-1]){
          const p=ends.get(start+r)
          if(!p||p.length>min)return false
        }
      }
    }
    return true
  }
  function visit(a,g,t,d,held,set,show,R,ends=null){
    stats.visited++
    // Below this public prefix all relevant uncertainty has resolved.
    // Preserve the earliest attainable time per (piece suffix, hole).
    if(prune&&show&&t>=U){
      if(!ends){
        ends=new Map()
      }
      if(ends.size&&covered(ends,set,R,t+G+1-d))return
    }
    if(d>G){save(R,set,show,ends);return}
    if(d===G&&R<0){
      for(let c=0;c<10;c++)if(c!==H[G-1])visit(a,g,t,d,held,set,show,c,ends)
      return
    }
    const h=d===G?R:H[d],spare=d+2-t
    if(spare<0||bound({a,h:1<<h})>spare)return
    const blocks=t<6?[set]:t===6?byX:set.map(i=>[i])
    for(const sub of blocks){
      const c=t<6?q[t]:bag[sub[0]][t-6]
      for(const p of c===held?[c]:[c,held]){
        for(let y=-1;y<=(spare?a.length:-1);y++){
          if(ends&&ends.size&&covered(ends,sub,R,t+G+1-d+Number(y>=0)))break
          if(y>0&&spare===1&&a[0]>>h&1)break
          for(const f of y<0?digs[p][h]:forms[p]){
            if(y===0&&spare===1&&(a[0]>>h&1)&&(a[0]|f.rows[0])!==1023)continue
            const b=lock(a,g,h,f,y,rem-d)
            if(!b)continue
            const nd=d+Number(y<0)
            path.push({a,g,h,c,f,y,key:code(f,y)})
            visit(b[0],b[1],t+1,nd,p===c?held:c,sub,show||((b[1]+nd>G)?t+1:0),R,ends)
            path.pop()
          }
        }
      }
    }
  }
  visit(A,G,0,0,r,all,0,-1)
  return {root,bag,unit,stats,L,skip:H.at(-1)}
}

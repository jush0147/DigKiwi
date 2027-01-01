// Public-state solver. No five-letter continuation or played trace is an input.
import assert from 'node:assert/strict'
import {world,decode} from '../hold_order/search.mjs'
import {matrix,lock} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
export {types,decode}
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const code=(f,y)=>types.indexOf(f.p)*4096+f.r*512+f.x*32+y+1
const pop=Array.from({length:128},(_,i)=>i.toString(2).replaceAll('0','').length)
// Numbers of possible orders in each observable history block.
const spans={2:[2,1,1,1],3:[6,2,1,1,1],4:[24,6,2,1,1,1]}
function node(j,width){
  return {j,width,arcs:new Map(),support:new Uint8Array(width[0])}
}
// The node with j fixed placements stores V after j reveals. Q and
// possible sum the node's children over reveal j before it arrives.
function price(n){
  const {j,width}=n,N=width[0],b=width[j],p=width[j-1]
  const value=new Uint8Array(N/b),pick=[]
  if(j===width.length-1){
    for(let w=0;w<N;w++)value[w]=pop[n.support[w]]
  }else{
    for(const [key,child]of n.arcs){
      price(child)
      for(let i=0;i<value.length;i++)if(child.q[i]>value[i]){
        value[i]=child.q[i]
        pick[i]=key
      }
      for(let w=0;w<N;w++)n.support[w]|=child.support[w]
    }
  }
  n.value=value
  n.pick=pick
  const oracle=new Uint8Array(N/b)
  for(let w=0;w<N;w++)oracle[Math.floor(w/b)]+=pop[n.support[w]]
  n.oracle=oracle
  for(let i=0;i<value.length;i++)assert(value[i]<=oracle[i])
  if(!j)return
  const q=new Uint8Array(N/p),possible=new Uint8Array(N/p)
  for(let i=0;i<value.length;i++){
    q[Math.floor(i*b/p)]+=value[i]
    possible[Math.floor(i*b/p)]+=oracle[i]
  }
  n.q=q
  n.possible=possible
}
export function solution(n,w,c,forced=null){
  const {j,width}=n
  if(j<width.length-1){
    const key=forced??n.pick[Math.floor(w/width[j])]
    const child=n.arcs.get(key)
    return child?solution(child,w,c):null
  }
  if(!(n.support[w]&1<<c))return null
  const r=n.rows.find(v=>v.mask&1<<w&&v.bonus.mask&1<<c)
  return r.bonus.last?[...r.path,r.bonus.last[c]]:r.path
}

export function solve(o){
  const {a:A,g:G,q,H,r:R,rem,pool}=matrix(o)
  const m=pool.length,L=7+m,D=L-2,width=spans[m]
  assert(o.hold&&width&&G>=D)
  const z=world(pool,false)
  const root=node(0,width),path=[],memo=new Map(),final=new Map()
  const stats={nodes:0,motion:0,accepted:0,early:0}
  const complete={mask:127}
  function cost(a,g,h,f,y){
    if(open(a,g,f,y))return 12
    const id=[g,h,code(f,y),...a].join()
    if(memo.has(id))return memo.get(id)
    stats.motion++
    const n=distance(a,g,h,f,y,false)
    memo.set(id,n)
    return n
  }
  function extra(a,g,r){
    const key=[r,g,...a].join()
    if(final.has(key))return final.get(key)
    const h=H[D-1]
    const land=(p,limit)=>digs[p][h].find(f=>lock(a,g,h,f,-1,rem-D+1)&&cost(a,g,h,f,-1)<=limit)
    const held=spawn(a,g,h,r)&&land(r,39)
    let mask=0
    const last=[...types].map((p,i)=>{
      const f=spawn(a,g,h,p)&&(held||land(p,40))
      if(!f)return 0
      mask|=1<<i
      return code(f,-1)
    })
    const result={last,mask}
    final.set(key,result)
    return result
  }
  function save(a,g,d,stock){
    let mask=stock.mask
    for(let j=0;j<path.length;j++){
      const s=path[j]
      if(s.valid===undefined){
        const {a,g,h,f,y}=s
        const len=cost(a,g,h,f,y)
        let valid=0
        if(len<=40&&spawn(a,g,h,f.p)){
          if(j<6){
            if(spawn(a,g,h,q[j])&&len+Number(q[j]!==f.p)<=40)valid=z.full
          }else if(len<=39&&g+a.length<=16)valid=z.full
          else{
            for(const [w,word]of z.words.entries()){
              const p=word[j-6]
              if(spawn(a,g,h,p)&&len+Number(p!==f.p)<=40)valid|=1<<w
            }
          }
        }
        s.valid=valid
      }
      mask&=s.valid
      if(!mask)return
    }
    const bonus=d===D?complete:extra(a,g,stock.h)
    if(!bonus.mask)return
    stats.accepted++
    if(d===D)stats.early++
    let n=root
    for(let j=0;j<=m;j++){
      const k=path[j].key
      if(!n.arcs.has(k))n.arcs.set(k,node(j+1,width))
      n=n.arcs.get(k)
    }
    if(!n.rows)n.rows=[]
    n.rows.push({mask,path:path.map(s=>s.key),bonus})
    for(let m=mask;m;m&=m-1)n.support[31-Math.clz32(m&-m)]|=bonus.mask
  }
  function walk(a,g,t,d,r,stock){
    stats.nodes++
    if(d===D||t===L-1){assert(d>=D-1);save(a,g,d,stock);return}
    const h=H[d],spare=2+d-t
    const blocked=a[0]>>h&1
    if(!spare&&blocked)return
    if(t===6)stock=z.root[r]
    const cur=q[t]
    const choices=t<6?(cur===r?[[cur,null]]:[[cur,null],[r,null]]):stock.children
    for(const [p,next]of choices){
      for(let y=-1;y<=(spare?a.length:-1);y++){
        if(y>0&&spare===1&&blocked)break
        for(const f of y<0?digs[p][h]:forms[p]){
          if(y===0&&spare===1&&blocked&&(a[0]|f.rows[0])!==1023)continue
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          path.push({a,g,h,f,y,key:code(f,y)})
          walk(b[0],b[1],t+1,d+Number(y<0),p===cur?r:cur,next)
          path.pop()
        }
      }
    }
  }
  walk(A,G,0,0,R,null)
  price(root)
  return {root,words:z.words,stats}
}

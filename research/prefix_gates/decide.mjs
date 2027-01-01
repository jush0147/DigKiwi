// At a fixed action prefix of length j, value is indexed by the j
// revealed sources. An impossible subtree has value -1, distinct from 0.
import assert from 'node:assert/strict'
import {engine,prefix} from './routes.mjs'
const count=Array.from({length:128},(_,n)=>n.toString(2).replaceAll('0','').length)

function child(node,key){
  let v=node.arcs.get(key)
  if(!v)node.arcs.set(key,v={key,cover:0,arcs:new Map()})
  return v
}
function groups(rows){
  const tree={arcs:new Map()}
  for(const r of rows){
    const [a,b,c,d,e]=r.path
    const A=child(tree,a),B=child(A,b),C=child(B,c),P=child(C,d*32768+e)
    A.cover|=r.mask;B.cover|=r.mask;C.cover|=r.mask
    if(!P.rows)P.rows=[]
    P.rows.push(r)
  }
  return tree
}
function init(u,n){
  u.value=Array(n).fill(-1)
  u.take=Array(n).fill(null)
}
function choose(u,v,stride){
  // One common action for every word in each block, then sum the
  // optimal child values. All children must meet the basic guarantee.
  for(let j=0;j<u.value.length;j++){
    let n=0
    for(let i=j*stride;i<(j+1)*stride;i++){
      if(v.value[i]<0){n=-1;break}
      n+=v.value[i]
    }
    if(n>u.value[j]){u.value[j]=n;u.take[j]=v}
  }
}
export function solve(e,rows,protect){
  const tree=groups(rows)
  init(tree,1)
  for(const A of tree.arcs.values()){
    if(A.cover!==e.z.full)continue
    init(A,4)
    for(const B of A.arcs.values()){
      if(!e.z.obs[1].some(v=>(v&B.cover)===v))continue
      init(B,12)
      for(const C of B.arcs.values()){
        if(!e.z.obs[2].some(v=>(v&C.cover)===v))continue
        init(C,24)
        for(const P of C.arcs.values()){
          // On an order w, the next-bag source is unknown until after
          // lock five. Then any supplying route with this stem is usable.
          const bits=new Int16Array(24).fill(-1)
          for(const r of P.rows){
            let mask=0
            const actions=e.extra(r)
            for(let l=0;l<7;l++)if(actions[l])mask|=1<<l
            for(let m=r.mask;m;m&=m-1){
              const w=31-Math.clz32(m&-m)
              bits[w]=Math.max(0,bits[w])|mask
            }
          }
          P.bits=bits
          for(let w=0;w<24;w++){
            const v=bits[w]
            if(v<0||protect&&(v&protect[w])!==protect[w])continue
            if(count[v]>C.value[w]){C.value[w]=count[v];C.take[w]=P}
          }
        }
        choose(B,C,2)
      }
      choose(A,B,3)
    }
    choose(tree,A,4)
  }
  return tree
}
function leaves(tree,w){
  const a=tree.take[0],b=a.take[Math.floor(w/6)],c=b.take[w>>1],p=c.take[w]
  return {a,b,c,p}
}
export function policy(tree,fixed){
  if(tree.value[0]<0)return null
  return Array.from({length:24},(_,w)=>{
    let {p}=leaves(tree,w)
    if(fixed){
      const s=leaves(fixed,w)
      p=tree.arcs.get(s.a.key).arcs.get(s.b.key).arcs.get(s.c.key).arcs.get(s.p.key)
    }
    const rows=p.rows.filter(r=>r.mask&1<<w)
    return Array.from({length:7},(_,l)=>{
      const r=rows.find(v=>v.extra[l])??rows[0]
      return {path:r.extra[l]?[...r.path,r.extra[l]]:r.path,end:[r.h,r.g,...r.a].join(','),k:r.k}
    })
  })
}
const rootScores=t=>[...t.arcs.values()].filter(a=>a.value?.every(n=>n>=0))
  .map(a=>[a.key,a.value.reduce((x,y)=>x+y,0)]).sort(([a],[b])=>a-b)

function gates(e,trees,stage,mode){
  const map=new Map(),cuts={absent:0,solved:0,open:0}
  function allow(key,u,h){
    if(!map.has(key))map.set(key,new Map())
    const m=map.get(key)
    m.set(u,(m.get(u)||0)|e.target(h))
    cuts.open++
  }
  function pending(v,n){
    if(v===n&&mode==='exact'){cuts.solved++;return false}
    return true
  }
  for(const [h,t]of Object.entries(trees)){
    if(t.value[0]<0)continue
    for(const A of t.arcs.values()){
      if(!A.value||A.value.includes(-1)){cuts.absent++;continue}
      for(let i=0;i<4;i++){
        const x=e.z.words[i*6][0]
        if(x===h||!pending(A.value[i],42))continue
        if(stage===2){allow(A.key,x,h);continue}
        for(const B of A.arcs.values()){
          if(!B.value||B.value.slice(i*3,i*3+3).includes(-1)){cuts.absent++;continue}
          for(let j=3*i;j<3*i+3;j++){
            const xy=e.z.words[j*2].slice(0,2)
            if(xy[1]===h||!pending(B.value[j],14))continue
            if(stage===3){allow(prefix(A.key,B.key,0,2),xy,h);continue}
            for(const C of B.arcs.values()){
              if(!C.value||C.value[2*j]<0||C.value[2*j+1]<0){cuts.absent++;continue}
              for(let w=2*j;w<=2*j+1;w++){
                const xyz=e.z.words[w].slice(0,3)
                if(xyz[2]!==h&&pending(C.value[w],7))allow(prefix(A.key,B.key,C.key,3),xyz,h)
              }
            }
          }
        }
      }
    }
  }
  return {map,cuts}
}
export function search(o,mode){
  const e=engine(o),log=[]
  const direct=mode==='full'
  e.start(!direct)
  let trees={},first=null
  for(let k=direct?4:1;k<=4;k++){
    let cuts
    if(k!==1&&!direct){
      const gate=gates(e,trees,k,mode)
      cuts=gate.cuts
      e.more(k,gate.map)
    }
    const next={}
    for(const h of e.pool){
      const a=e.rows[h]
      if(trees[h]?.n===a.length)next[h]=trees[h]
      else{
        const t=solve(e,a)
        t.n=a.length
        next[h]=t
      }
    }
    trees=next
    if(k===1)first=trees
    log.push({k,...e.stats,cuts,values:Object.fromEntries([...e.pool].map(h=>[h,trees[h].value[0]]))})
  }
  const scores=Object.fromEntries([...e.pool].map(h=>[h,rootScores(trees[h])]))
  return {e,trees,first,scores,log}
}

// Counterfactual restrictions are priced on the full action set. Reuse
// the deterministic slot-one policy, including its concrete tie choices.
export function losses(full,first,h){
  const base=first[h],t=full.trees[h]
  const lock=[0,0,0,0],must=[]
  for(let w=0;w<24;w++){
    const {a,b,c,p}=leaves(base,w)
    must.push(p.bits[w])
    const A=t.arcs.get(a.key),B=A.arcs.get(b.key),C=B.arcs.get(c.key),P=C.arcs.get(p.key)
    if(w%6===0)lock[0]+=A.value[w/6]
    if(w%2===0)lock[1]+=B.value[w/2]
    lock[2]+=C.value[w]
    lock[3]+=count[P.bits[w]]
  }
  const protectedTree=solve(full.e,full.e.rows[h],must)
  const best=t.value[0],keep=protectedTree.value[0],start=base.value[0]
  assert(best>=lock[0]&&lock[0]>=lock[1]&&lock[1]>=lock[2]&&lock[2]>=lock[3])
  assert(best>=keep&&keep>=lock[3]&&lock[3]>=start)
  return {start,lock,keep,best,protectedTree}
}

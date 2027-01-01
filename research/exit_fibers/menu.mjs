// Maximal sets of S that one route to R can preserve. At the first
// sight of S, R is already public. At most one relevant letter is left.
import {weight} from '../hidden_price/routes.mjs'
import assert from 'node:assert/strict'
export const columns=Array.from({length:10},(_,i)=>1<<i)
const mass=Array.from({length:1024},(_,a)=>columns.reduce((s,c,i)=>s+((c&a)?weight(i):0),0))
export const pairs=columns.flatMap((b,j)=>columns.slice(0,j).map(a=>a|b))
const make=()=>({next:new Map()})
function child(d,k,f){
  if(!d.has(k))d.set(k,f())
  return d.get(k)
}
export function tree(items){
  const root=make()
  for(const {w,R,stem,jR,jS,mask} of items){
    assert(!(mask>>R&1)&&mask&&jS>0&&jS<stem.length&&jS+1>=w.length)
    let a=root
    for(let j=0;j<jS;j++){
      const move=child(a.next,stem[j],()=>new Map())
      const id=w.slice(0,j+1)+(j+1>=jR?R:'?')
      a=child(move,id,()=>j+1===jS?{menu:new Map(),R}:make())
    }
    assert.equal(a.R,R)
    const opt=child(a.menu,jS<w.length?stem[jS]:0,()=>new Map())
    child(opt,w,()=>new Set()).add(mask)
  }
  return root
}
function subsets(m){
  const out=[]
  for(let i=m;i;i=(i-1)&m)out.push(i)
  return out
}
function maximal(st){
  const all=[...st]
  return all.filter(m=>!all.some(x=>x!==m&&(x&m)===m)).sort((a,b)=>a-b)
}
export function kernel(menu){
  const rows=Array.from(menu.values(),act=>[...act.values()].map(maximal))
  const active=rows.flat(2).reduce((a,m)=>a|m,0)
  const val=new Uint16Array(1024)
  for(const m of subsets(active)){
    let best=0
    for(const act of rows){
      let sum=0
      for(const options of act){
        let high=0
        for(const x of options)high=Math.max(high,mass[x&m])
        sum+=high
      }
      best=Math.max(best,sum)
    }
    val[m]=best
  }
  const full=columns.reduce((s,c)=>s+val[c],0)
  return {active,val,full}
}
// C[a] is the best total with one signal class a. At most k labels
// partition the active mask. Force its low bit into the first class.
export function adaptive({active,val,full}){
  const scores=[val[active]]
  if(scores[0]===full)return {scores,cut:full}
  let cut=0
  for(let x=1;x<1023;x=2*x+1)
    cut=Math.max(cut,val[x&active]+val[active&~x])
  let last=val
  const all=subsets(active)
  while(scores.at(-1)<full){
    const next=last.slice()
    for(const m of all){
      const lower=m&(m-1)
      for(let t=lower;t;t=(t-1)&lower)
        next[m]=Math.max(next[m],val[m^t]+last[t])
    }
    scores.push(next[active])
    assert(scores.length<=9)
    last=next
  }
  return {scores,cut}
}
export const modes=['full','cut',...Array.from({length:9},(_,j)=>'k'+(j+1))]
export const base=modes.length,offset=base+512
const size=offset+pairs.length
function zeros(){return new Int32Array(size)}
export function leafScores(k){
  const {active,val,full}=k
  const {scores,cut}=adaptive(k)
  const v=zeros()
  v[0]=full
  if(scores.length===1)return v.fill(full)
  v[1]=cut
  for(let j=0;j<9;j++)v[j+2]=scores[j]??full
  for(let m=0;m<512;m++)v[m+base]=val[active&m]+val[active&~m]
  for(const [i,m]of pairs.entries()){
    const lo=m&-m
    v[offset+i]=full-val[lo]-val[m^lo]+val[active&m]
  }
  return v
}
export const scale=r=>272*weight(r)/(18-weight(r))
export function score(t){
  const cache=new Map(),hist=[0,0,0,0,0,0,0,0,0,0]
  const head=[]
  function evaluate(node){
    if(node.menu){
      const k=kernel(node.menu)
      const key=[k.active,...subsets(k.active).map(m=>k.val[m])].join(',')
      if(!cache.has(key))cache.set(key,leafScores(k))
      const v=cache.get(key)
      hist[v.indexOf(v[0],2)-1]++
      return v.map(x=>x*scale(node.R))
    }
    const out=zeros()
    for(const [move,branch]of node.next){
      const sum=zeros()
      for(const item of branch.values()){
        const values=evaluate(item)
        for(let j=0;j<size;j++)sum[j]+=values[j]
      }
      for(let j=0;j<size;j++)if(sum[j]>out[j])out[j]=sum[j]
      if(node===t)head.push([move,sum])
    }
    return out
  }
  const v=evaluate(t)
  for(const j of [0,1,...Array.from({length:9},(_,i)=>i+2),base+31,base+341]){
    assert(v[j]<=v[0]&&v[j]>=v[2])
  }
  assert.equal(v[base],v[2])
  assert.equal(v[10],v[0])
  assert(v[1]<=v[3])
  const small=x=>Object.fromEntries(modes.map((k,j)=>[k,x[j]]))
  return {values:small(v),static:v.slice(base,offset),edges:pairs.filter((_,i)=>v[i+offset]<v[0]),
      hist,head:head.map(([m,x])=>[m,small(x)])}
}

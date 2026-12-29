// Independent fixed-policy check. Test the right limit of a candidate
// spread, incrementally adding only challenging success sets.
import assert from 'node:assert/strict'
import {best,sum} from './policies.mjs'
import {weight} from './choose.mjs'


import {fraction,cmp,safe} from './fixed.mjs'
function defender(a,qs,w,stats,[n,d]){
  // A row's j-th score is d times its mass plus (n-d) times
  // the overlap. On equal scores the larger overlap wins at K+ε.
  function dominates(u,v){
    if(!w.length)return u[0]>=v[0]
    const base=d*(u[0]-v[0])
    for(let i=1;i<u.length;i++){
      const diff=u[i]-v[i],margin=base+(n-d)*diff
      if(margin<0||margin===0&&diff<0)return false
    }
    return true
  }
  function prune(rows){
    const out=[]
    for(const r of rows){
      if(out.some(x=>dominates(x.z,r.z)))continue
      for(let j=out.length-1;j>=0;j--)if(dominates(r.z,out[j].z)){
        out[j]=out.at(-1)
        out.pop()
      }
      out.push(r)
      if(out.length>5000)throw Error('frontier budget')
    }
    stats.peak=Math.max(stats.peak,out.length)
    return out
  }
  function frontier(f){
    let bank=[{z:[sum(f.fixed),...qs.map(q=>sum(f.fixed.filter(j=>q.has(j))))],fixed:f.fixed}]
    const terms=f.choices.map(c=>prune(c.parts.flatMap(frontier)))
    // Upper relaxation. Let every not-yet-chosen term respond
    // separately to each rival. A partial sum still needs to be
    // competitive against each one even with this much freedom.
    const score=(z,i)=>z[0]*d+(n-d)*z[i+1]
    const envelope=terms.map(options=>w.map((u,i)=>options.reduce((m,x)=>Math.max(m,score(x.z,i)),0)))
    const need=w.map((u,i)=>u*n-envelope.reduce((m,x)=>m+x[i],0))
    for(const [j,options]of terms.entries()){
      for(let i=0;i<need.length;i++)need[i]+=envelope[j][i]
      const amount=bank.length*options.length
      if(amount>2000000)throw Error("frontier budget")
      stats.pairs+=amount
      const next=[]
      for(const l of bank)for(const r of options){
        if(f===a&&need.some((x,i)=>score(l.z,i)+score(r.z,i)<x))continue
        next.push({z:l.z.map((v,i)=>v+r.z[i]),l,r})
      }
      bank=prune(next)
      if(!bank.length)return bank
    }
    return bank
  }
  const rows=frontier(a)
  if(!rows.length)return {upper:[0,1]}
  let chosen,upper=[0,1]
  for(const r of rows){
    const rho=safe(r.z,w)
    if(!chosen||cmp(rho,upper)>0||cmp(rho,upper)===0&&r.z[0]>chosen.z[0]){
      chosen=r
      upper=rho
    }
  }
  const ids=new Set()
  function expand(r){
    if(r.fixed){for(const j of r.fixed)ids.add(j)}
    else {expand(r.l);expand(r.r)}
  }
  expand(chosen)
  assert.equal(sum(ids),chosen.z[0])

  return {ids,upper}
}

// For a single incumbent P, find the minimum ratio over all challengers.
// Maximize the excess at the current bound until the envelope touches it.
function reply(b,ids){
  const v=sum(ids)
  const constant=best(b)
  if(constant.score>v)return {bound:[0,1],prev:new Set(constant.ids)}
  let n=1,d=0,prev
  for(let i=0;i<100;i++){
    const q=best(b,j=>weight(j)*(ids.has(j)?d:n))
    assert(Number.isSafeInteger(q.score)&&Number.isSafeInteger(d*v))
    if(q.score<=d*v)return {bound:[n,d],prev}
    const both=sum(q.ids.filter(j=>ids.has(j)))
    const next=fraction(v-both,sum(q.ids)-both)
    if(d)assert(cmp(next,[n,d])<0)
    ;[n,d]=next
    prev=new Set(q.ids)
  }
  throw Error('envelope budget')
}

export function right(a,b){
  const stats={peak:0,pairs:0},qs=[],w=[]
  let k=[1,1],increments=0
  const mass=sum(a.ids)
  for(let step=0;step<100;step++){
    assert(Number.isSafeInteger(mass*k[0]))
    const {ids,upper}=defender(a,qs,w,stats,k)
    if(cmp(upper,k)<=0)return {radius:k,increments,cuts:qs.length,...stats}
    const {bound,prev}=reply(b,ids)
    if(!bound[1])return {radius:bound,increments,cuts:qs.length,...stats}
    // prev rules out this incumbent immediately to the right of bound.
    if(cmp(bound,k)>0){k=bound;increments++}
    qs.push(prev)
    w.push(sum(prev))
  }
  throw Error('cut budget')
}

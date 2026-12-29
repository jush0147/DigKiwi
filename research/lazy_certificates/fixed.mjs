// Exploratory after freeze. Maximize the price spread a single public
// policy can withstand. Expand only the rival supports actually needed.
import assert from 'node:assert/strict'
import {best,sum} from './policies.mjs'
import {weight} from './choose.mjs'

const dominates=(u,v)=>u.every((x,j)=>x>=v[j])
const gcd=(a,b)=>b?gcd(b,a%b):a
export function fraction(n,d){
  const g=gcd(n,d)
  return [n/g,d/g]
}
export function cmp([n,d],[x,y]){
  assert(Number.isSafeInteger(n*y)&&Number.isSafeInteger(d*x))
  return n*y-d*x
}
// [1,0] denotes infinity. Each entry of z is a rounded mass.
export function safe(z,w){
  let r=[1,0]
  for(let j=0;j<w.length;j++)if(z[j+1]<w[j]){
    const b=[z[0]-z[j+1],w[j]-z[j+1]]
    if(cmp(b,r)<0)r=b
  }
  return fraction(...r)
}
function defender(a,qs,w,stats){
  function prune(rows){
    const out=[]
    for(const r of rows){
      if(out.some(x=>dominates(x.z,r.z)))continue
      for(let j=out.length-1;j>=0;j--)if(dominates(r.z,out[j].z)){
        out[j]=out.at(-1)
        out.pop()
      }
      out.push(r)
      if(out.length>12000)throw Error('frontier budget')
    }
    stats.peak=Math.max(stats.peak,out.length)
    return out
  }
  function frontier(f){
    let bank=[{z:[sum(f.fixed),...qs.map(q=>sum(f.fixed.filter(j=>q.has(j))))],fixed:f.fixed}]
    for(const c of f.choices){
      const options=prune(c.parts.flatMap(frontier))
      const amount=bank.length*options.length
      if(amount>200000)throw Error('frontier budget')
      stats.pairs+=amount
      bank=prune(bank.flatMap(l=>options.map(r=>({z:l.z.map((v,j)=>v+r.z[j]),l,r}))))
    }
    return bank
  }
  const rows=frontier(a)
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
  assert(cmp(upper,[1,1])>=0)
  return {ids,upper}
}
export function fixed(a,b){
  const stats={peak:0,pairs:0},qs=[],w=[]
  for(let step=0;step<50;step++){
    const {ids,upper}=defender(a,qs,w,stats)
    const [n,d]=upper
    const q=best(b,j=>weight(j)*(ids.has(j)?d:n))
    const v=sum(ids)
    assert(Number.isSafeInteger(q.score)&&Number.isSafeInteger(d*v))
    if(q.score<=d*v)return {radius:upper,steps:step,policyMass:v,...stats}
    qs.push(new Set(q.ids))
    w.push(sum(q.ids))
  }
  throw Error('iteration budget')
}

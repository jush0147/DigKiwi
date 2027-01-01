// Post hoc. Can pairwise tests replace testing whole sets of columns?
import {kernel,tree,scale} from './menu.mjs'
import {gunzipSync} from 'node:zlib'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const counts=Array.from({length:1024},(_,m)=>m.toString(2).replaceAll('0','').length)
const count=(h,k)=>h[k]=(h[k]??0)+1
function* subs(m){for(let s=m;s;s=(s-1)&m)yield s}
function* bits(m){for(;m;m&=m-1)yield m&-m}
const stats={orders:{},maxOrder:{},contexts:{},roots:{},windows:[],examples:{}}
function cover(A,forbidden){
  const dp=new Uint8Array(1024)
  for(const m of [...subs(A)].reverse()){
    if(!forbidden.some(e=>(m&e)===e)){dp[m]=1;continue}
    dp[m]=10
    for(const part of subs(m&(m-1)))dp[m]=Math.min(dp[m],dp[part]+dp[m^part])
  }
  return dp[A]
}
function context(menu,ref){
  const {active,val,full}=kernel(menu)
  const perfect=m=>val[m]===[...bits(m)].reduce((s,b)=>s+val[b],0)
  let k=1,p=1,max=0
  if(!perfect(active)){
    const edges=[]
    for(const m of subs(active)){
      if(perfect(m)||![...bits(m)].every(b=>perfect(m^b)))continue
      const n=counts[m]
      count(stats.orders,n)
      max=Math.max(max,n)
      edges.push(m)
      stats.examples[n]??={...ref,edge:m,score:val[m],single:[...bits(m)].map(b=>val[b]),deleted:[...bits(m)].map(b=>val[m^b])}
    }
    k=cover(active,edges)
    p=cover(active,edges.filter(m=>counts[m]===2))
    if(k!==p)stats.examples.gap??={...ref,active,edges,k,p}
  }
  count(stats.maxOrder,max)
  count(stats.contexts,[p,k])
  return {v:full*scale(ref.r),k,p}
}
function solve(node,ref){
  if(node.menu)return context(node.menu,{...ref,r:node.R})
  let v=0,k=10,p=10
  for(const [key,labels] of node.next){
    let sum=0,k0=1,p0=1
    for(const [id,child] of labels){
      const s=solve(child,{...ref,prefix:[...ref.prefix,[key,id]]})
      sum+=s.v
      k0=Math.max(k0,s.k)
      p0=Math.max(p0,s.p)
    }
    if(sum>v){v=sum;k=k0;p=p0}
    else if(sum===v){k=Math.min(k,k0);p=Math.min(p,p0)}
  }
  return {v,k,p}
}
for(let i=0;i<192;i++){
  const data=JSON.parse(gunzipSync(readFileSync('blind/'+String(i).padStart(2,'0')+'.json.gz')))
  for(const row of data){
    if(!row.full)continue
    const {v,k,p}=solve(tree(row.items),{i,t:row.t,prefix:[]})
    assert.equal(v,row.full)
    assert(p<=k&&row['k'+k]===v&&(k===1||row['k'+(k-1)]<v))
    count(stats.roots,[p,k])
    if(p<k)stats.windows.push({i,t:row.t,p,k})
  }
}
console.log(JSON.stringify(stats,null,2))

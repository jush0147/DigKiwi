import {solve,supply,pop,decode} from './late.mjs'
import {normalize} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'

function best(choices) {
  let winner={mask:0n,n:0,routes:[]}
  for(const x of choices)if(x.n>winner.n)winner=x
  return winner
}
function join(x,y){
  return {mask:x.mask|y.mask,n:pop(x.mask|y.mask),routes:x.routes.concat(y.routes)}
}
function select(items,obs,t,mask,fixed,protect=0n,commit=null){
  if(!items.length)return best([])
  if(t===3||items.length===1){
    const x=items[0],m=x.mask&mask
    const routes=[]
    let covered=0n
    for(const v of x.routes){
      const bits=v.bits&m&~covered
      if(bits)routes.push({bits,moves:v.moves})
      covered|=bits
    }
    assert(covered===m)
    return {n:pop(m),mask:m,routes}
  }
  let ans=best([])
  const actions=new Map()
  for(const v of items){
    const a=v.steps[t]
    if(!actions.has(a))actions.set(a,[])
    actions.get(a).push(v)
  }
  for(const subset of (t<fixed?[mask]:obs[t])){
    const common=subset&mask
    if(!common)continue
    let w=best([])
    for(const [act,children] of actions){
      if(commit&&(common&protect)&&act!==commit[t])continue
      const active=children.filter(x=>x.mask&common)
      if(active.length){
        const v=select(active,obs,t+1,common,fixed,protect,commit)
        const cmp=protect?pop(v.mask&protect)-pop(w.mask&protect):0
        if(cmp>0||!cmp&&v.n>w.n)w=v
        if(w.mask===common)break
      }
    }
    ans=join(ans,w)
  }
  return ans
}
function options(p,fast){
  const a=[]
  for(const g of p.groups){
    const row=fast?[g.arrivals[p.e]]:g.arrivals
    let mask=0n,routes=[]
    for(const v of row)if(v){
      mask|=v.mask
      routes=routes.concat(v.routes)
    }
    if(mask)a.push({steps:g.steps,mask,routes})
  }
  return a
}
function value(p,wide,fast){
  const {obs,full}=supply(p.pool)
  const a=options(p,fast)
  const act=(v)=>decode(v.steps[0]).join('/')
  const oracle=pop(a.reduce((m,v)=>m|v.mask,0n))
  const now=select(a,obs,0,full,1)
  const after2=select(a,obs,0,full,2).n
  const after3=select(a,obs,0,full,3).n
  const one=select(a.filter(v=>act(v)===wide),obs,0,full,1).n
  let late=fast?p.fastFixed:p.fixed
  if(!late||fast&&p.fastFixed.j!==p.e)late=best([])
  assert(late.n<=after3&&after3<=after2&&after2<=now.n&&now.n<=oracle&&one<=now.n)
  return {scores:[late.n,after3,after2,now.n,oracle,one],now,late}
}
export function price(o,d,gravity=false){
  const wide=normalize(o,d)
  const p=solve(o,gravity)
  const free=value(p,wide,false),fast=value(p,wide,true)
  assert(free.scores.every((v,i)=>v>=fast.scores[i]))
  const {obs,full}=supply(p.pool),a=options(p,false)
  const ref=free.late
  const safe=select(a,obs,0,full,1,ref.mask)
  const wait=select(a,obs,0,full,1,ref.mask,ref.routes[0]?.moves)
  assert((safe.mask&ref.mask)===ref.mask&&(wait.mask&ref.mask)===ref.mask)
  assert(ref.n<=wait.n&&wait.n<=safe.n&&safe.n<=free.now.n)
  return {wait,safe,summary:[o.locked,p.pool.length,p.bag.length,p.e,...free.scores,...fast.scores,wait.n,safe.n],p,free,fast}
}

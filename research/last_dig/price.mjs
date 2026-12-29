// Public backup follows #321, replacing the complete three-hole suffix.
// Compile directly up to the old holes with no #314 masks.
import {machine,index} from './edges.mjs'
import {words} from '../after_success/solve.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import assert from 'node:assert/strict'
const cols=[0,1,2,3,4,5,6,7,8,9]
function add(m,id,b,v){
  const p=m.get(id)
  if(p){p[0]+=b;p[1]+=v}
  else m.set(id,[b,v])
}

export function evaluate(o,rep,{observe=null,leaf=null,endpoint=null}={}){
  if(!rep.tree){
    let k=o.last.length,n=729
    for(let j=0;j<o.g-2;j++){n*=k;if(!--k)k=7}
    return {unit:n,output:{},stats:{leaves:0,rows:0}}
  }
  const W=words({...o,g:o.g+1})
  const extra=W.length/rep.W.length
  const stats={leaves:0,rows:0}
  const {state,through,last}=machine(stats,observe)
  const unit=W.length*729,base=unit+1
  const sequences=W.map(w=>[...o.ready+w].map(index))
  const skip=+o.h.at(-1)
  const spans=[]
  for(let j=0;j<=W[0].length;j++)spans[j]=W.filter(w=>w.startsWith(W[0].slice(0,j))).length
  const output={}
  const bits=1023
  // A label is the first word index with this public prefix plus the
  // first known columns. Refinement is monotone along each path.
  function group(t,g,d){
    const seen=Math.min(3,g+d-o.g),step=spans[t]||1
    if(step===1&&seen===3)return null
    const stride=1000*step,mult=10**(3-seen)
    return {seen,id:v=>v-v%stride+v%1000-v%mult}
  }

  function packed(n){
    const result=new Map(),s=state(n.a,n.g)
    stats.leaves++
    const row=new Uint16Array(extra*100)
    const hold=index(n.u)
    const free=n.t===o.g
    for(let j=0;j<rep.W.length;j++){
      if(n.x&&rep.W[j][0]!==n.x)continue
      const start=j*extra,q=sequences[start]
      const t=n.t
      row.fill(0)
      through(s,hold,q[t],q[t+1],free,(r,b,v,l)=>{
        if(r===skip)return
        through(b,v,q[t+l],q[t+l+1],free&&l===1,(h,a,u,m)=>{
          if(h===r)return
          const c=l+m===2&&free?q[t+2]:-1
          const k=r*10+h
          stats.visits++
          const masks=endpoint?[]:null
          for(let e=0;e<extra;e++){
            const x=sequences[start+e].at(-1)
            const score=last(a,u,c,x)&~(1<<h)
            row[e*100+k]|=1024|score
            if(endpoint)masks.push(score)
          }
          if(endpoint)endpoint(n,j,k,a,u,c,masks)
        })
      })
      for(let i=0;i<row.length;i++)if(row[i]){
        result.set(100*start+i,row[i]&bits)
        stats.rows++
      }
    }
    if(leaf)leaf(n,result)
    return result
  }
  function unpack(m,parent){
    const a=new Map()
    for(const [j,v]of m){
      const id=parent.id(10*j)
      if(parent.seen===3){
        for(const t of cols)if(t!==j%10){
          const b=v>>t&1
          add(a,id+t,base+b,b)
        }
      }else add(a,id,base*9+count[v],count[v])
    }
    return a
  }
  function visit(n,parent){
    const own=group(n.t,n.g,n.d)
    if(!own){
      let m
      if(!n.children)m=packed(n)
      else{
        m=new Map()
        for(const c of n.children)
          for(const [j,x]of visit(c,null))m.set(j,(m.get(j)||0)|x)
      }
      return parent?unpack(m,parent):m
    }
    assert(n.children&&parent)
    const best=new Map()
    for(const c of n.children){
      const v=visit(c,own)
      for(const [id,[a,b]]of v){
        const prev=best.get(id)
        if(!prev)best.set(id,[a,b])
        else {prev[0]=Math.max(prev[0],a);prev[1]=Math.max(prev[1],b)}
      }
    }
    const result=new Map()
    for(const [id,[x,y]]of best)add(result,parent.id(id),x,y)
    return result
  }
  const root=group(0,o.g,0)
  for(const c of rep.tree.children){
    const v=visit(c,root)
    if(!v.size)continue
    const [n,free]=v.get(0)
    const keep=n%base,prior=Math.floor(n/base)
    assert(Number.isSafeInteger(n)&&keep<=free&&free<=prior&&prior<=unit)
    output[c.move]={prior,keep,free}
  }
  return {output,unit,stats}
}

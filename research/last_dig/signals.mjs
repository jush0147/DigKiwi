// Reveal the last source X and/or third new hole T on schedule.
// Withhold each excluded signal and any later signals of its kind
// until S is dug. All four modes optimize every decision from scratch.
import {words} from '../after_success/solve.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {evaluate} from './price.mjs'
import assert from 'node:assert/strict'
function plus(m,k,v){m.set(k,(m.get(k)||0)+v)}
function max(m,k,v){if(v>(m.get(k)||0))m.set(k,v)}
function size(W){
  const sizes=[]
  for(let i=0;i<=W[0].length;i++){
    const p=W[0].slice(0,i)
    sizes.push(W.filter(w=>w.startsWith(p)).length)
  }
  return sizes
}
export function signals(o,rep,{inspect=null,leaf=null,observe=null}={}){
  if(!rep.tree)return {v:evaluate(o,rep),arms:{},scores:[0,0,0,0]}
  const W=words({...o,g:o.g+1})
  const spans=[size(rep.W),size(W)]
  const extra=W.length/rep.W.length
  const tables=new Map()
  function endpoint(n,j,k,a,u,c,masks){
    if(inspect)inspect(n,j,k,a,u,c,masks)
    let sum=0,bits=0
    for(const m of masks){sum+=count[m];bits|=m}
    if(!sum)return
    if(!tables.has(n))tables.set(n,[new Map(),new Map(),new Map()])
    const [none,x,t]=tables.get(n),id=j*100+k
    max(none,id,sum)
    for(let e=0;e<extra;e++)max(x,100*(j*extra+e)+k,count[masks[e]])
    for(let m=bits;m;m&=m-1){
      const bit=m&-m
      let q=0
      for(const v of masks)if(v&bit)q++
      max(t,10*id+31-Math.clz32(bit),q)
    }
  }
  const v=evaluate(o,rep,{endpoint,leaf,observe})
  function limited(mode){
    const X=mode===1?1:0,H=mode===2?3:2,range=10**H
    function roll(n,group){
      if(!n.children){
        const m=tables.get(n)?.[mode]
        if(!m)return null
        if(!group)return m
        const result=new Map()
        for(const [k,v]of m)plus(result,group(k),v)
        return result
      }
      const step=spans[X][n.t]||1
      const seen=Math.min(H,n.g+n.d-o.g)
      const stride=step*range,pad=10**(H-seen)
      const own=step===1&&seen===H?null:id=>id-id%stride+id%range-id%pad
      const best=new Map()
      for(const child of n.children){
        const a=roll(child,own)
        if(a)for(const [k,v]of a)max(best,k,v)
      }
      if(!best.size)return null
      if(!group)return best
      const m=new Map()
      for(const [k,v]of best)plus(m,group(k),v)
      return m
    }
    const scores={}
    if(rep.tree)for(const c of rep.tree.children)if(v.output[c.move]){
      scores[c.move]=roll(c,()=>0)?.get(0)||0
    }
    return scores
  }
  const m=[0,1,2].map(limited),arms={}
  const scores=[0,0,0,0]
  for(const [k,z]of Object.entries(v.output)){
    const row=arms[k]=[...m.map(b=>b[k]),z.free]
    assert(row[0]<=row[1]&&row[0]<=row[2]&&row[1]<=row[3]&&row[2]<=row[3])
    for(let j=0;j<4;j++)scores[j]=Math.max(scores[j],row[j])
  }
  return {v,arms,scores}
}

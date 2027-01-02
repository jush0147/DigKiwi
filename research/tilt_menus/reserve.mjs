// One nominal backward pass with two masks per deadline.
// No script enumeration or adversarial re-solve is needed here.
import {compile} from '../cover_stop/prefix.mjs'
import {engine} from '../cover_stop/tail.mjs'
import {weight} from '../hidden_price/routes.mjs'
import {samples} from '../exit_fibers/source.mjs'

const mass=Array.from({length:1024},(_,m)=>
  m.toString(2).split('1').length*2-2-(m&1)-(m>>9))
const scale=r=>weight(r)*272/(18-weight(r))
const bit=(mask,k)=>BigInt(mask)<<BigInt(10*k)
const factor=Array.from({length:10},(_,r)=>scale(r))

function add(map,k,a){
  const b=map.get(k)
  if(!b)map.set(k,{...a})
  else {
    b.value+=a.value; b.ok|=a.ok; b.any|=a.any
    b.quick+=a.quick; b.early|=a.early; b.reachable|=a.reachable; b.best+=a.best
  }
}

function charge(mask){
  let cost=0
  for(let i=0;mask;i++,mask>>=10n)cost+=factor[i%10]*mass[Number(mask&1023n)]
  return cost
}

export function heads(o,dual=false){
  const rep=compile(o),{tree,W,G,q}=rep
  if(!tree)return []
  // Index words in canonical order for ties and serialization.
  const words=W.slice().sort()
  const queue=words.map(w=>q.join('')+w)
  const tail=engine(rep)
  function gather(n,out){
    if(n.children){
      for(const c of n.children)gather(c,out)
    }else{
      const t=n.t
      for(let i=0;i<queue.length;i++){
        const s=queue[i],{low:m,early:e}=tail(n,s[t],s[t+1],s[t+2],'exact')
        for(let r=0;r<10;r++)if(m[r]){
          const k=10*i+r
          const pair=out.get(k)||[0,0]
          pair[0]|=m[r]
          if(dual)pair[1]|=e[r]
          out.set(k,pair)
        }
      }
    }
    return out
  }
  const spans=words[0].split('').map((_,j)=>
    words.filter(w=>w.startsWith(words[0].slice(0,j))).length)
  function visit(n,group){
    const out=new Map()
    const span=spans[n.t]||1,seen=Math.min(2,n.g+n.d-G)
    if(seen===2&&span===1){
      // The parent never distinguishes S unless it lacks a letter.
      for(const [k,[mask,fast]] of gather(n,new Map())){
        const r=k%10
        function put(m,s){
          const ok=bit(m,k),early=bit(m&fast,k),quick=factor[r]*mass[m&fast]
          add(out,group(10*k+s),{value:factor[r]*mass[m],ok,any:ok,early,quick,reachable:early,best:quick})
        }
        if(group(0)===group(1))put(mask,0)
        else for(let s=0;s<10;s++)if(mask>>s&1)put(1<<s,s)
      }
      return out
    }
    const id=k=>k-k%(100*span)+k%100-k%10**(2-seen)
    const best=new Map()
    for(const c of n.children){
      for(const [k,a] of visit(c,id)){
        const b=best.get(k)
        if(!b)best.set(k,a)
        else{
          b.any|=a.any
          b.reachable|=a.reachable
          b.best=Math.max(b.best,a.best)
          if(a.value>b.value || (a.value===b.value && (a.quick>b.quick ||
             (a.quick===b.quick && (a.ok>b.ok || (a.ok===b.ok && a.early>b.early)))))){
            b.value=a.value
            b.ok=a.ok; b.quick=a.quick; b.early=a.early
          }
        }
      }
    }
    for(const [k,a] of best)add(out,group(k),a)
    return out
  }
  const rows=[]
  for(const c of tree.children){
    const a=visit(c,()=>0).get(0)
    if(a)rows.push({m:c.move,...a})
  }
  return rows.sort((a,b)=>b.value-a.value||a.m-b.m)
}

export function reserve(rows,rho=2){
  // At each step, among the remaining nominal leaders choose the one
  // that certifies the most discards. Retain its actual policy as witness.
  if(!Number.isSafeInteger(rho)||rho<1||rho>1000000)throw Error('integer multiplier out of range')
  const covered=(v,u,y,z)=>rho*v<=y || v+(rho-1)*charge(u & ~z)<=y
  const survivors=[]
  while(rows.length){
    let winner,left
    for(const y of rows){
      if(y.value!==rows[0].value)break
      const keep=rows.filter(x=>x!==y && !(
        covered(x.value,x.any,y.value,y.ok) && covered(x.best,x.reachable,y.quick,y.early)))
      if(!left||keep.length<left.length){winner=y.m;left=keep}
      if(!keep.length)break
    }
    survivors.push(winner)
    rows=left
  }
  return survivors
}

if(import.meta.filename===process.argv[1]){
  const dir=process.argv[2]||'blind',dual=process.argv[3]==='dual'
  for(let i=0;i<128;i++)for(const o of samples(i,dir)){
    const start=performance.now()
    const a=heads(o,dual)
    const kept=reserve(a)
    const ms=performance.now()-start
    const rows=a.map(({m,value,ok,any,early,quick,best,reachable})=>[
      m,value,ok.toString(16),any.toString(16),
      ...dual?[best,quick,early.toString(16),reachable.toString(16)]:[]])
    console.log(JSON.stringify({i,t:o.locked,rows,kept,ms}))
  }
}

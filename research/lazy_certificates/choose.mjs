// First move through the third new hole. Accept only #329's public tuple.
// A query is a zero (no recommendation), or a guaranteed positive maximizer.
import {compile} from '../last_dig/cut.mjs'
import {machine,index} from '../last_dig/edges.mjs'
import {words} from '../after_success/solve.mjs'
import {count} from '../one_more_dig/matrix.mjs'

import {open} from '../first_split/engine.mjs'
import {types,forms} from '../last_source/solver.mjs'
const thin=[...types].map(p=>forms[p].filter(f=>count[f.rows[0]]===1))
const f=h=>h===0||h===9?16:34
const mass=Array.from(count,(n,v)=>2*n-count[v&513])
const weights=Array.from({length:100},(_,i)=>f(Math.floor(i/10))*f(i%10))
export function weight(id){
  return weights[Math.floor(id/10)%100]*(id%10===0||id%10===9?1:2)
}
function plus(a,k,v){a.set(k,(a.get(k)||0)+v)}
function or(a,k,v){a.set(k,(a.get(k)||0)|v)}

// Word-major integer keys with three column digits. A full observation
// has no more choice constraints and can be stored as masks of T.
export function context(o,rep,stats){
  const {state,through,last}=machine(stats)
  const W=words({...o,g:o.g+1}),extra=W.length/rep.W.length
  const q=W.map(w=>[...o.ready+w].map(index))
  const bounds=new Map()
  for(const [i,w]of rep.W.entries()){
    if(!bounds.has(w[0]))bounds.set(w[0],[i,i])
    bounds.get(w[0])[1]++
  }
  const skip=+o.h.at(-1)
  const spans=W[0].split('').map((_,j)=>W.filter(w=>w.startsWith(W[0].slice(0,j))).length)
  function group(n){
    const h=Math.min(3,n.g+n.d-o.g),step=spans[n.t]||1
    if(h===3&&step===1)return null
    const stride=1000*step,gap=10**(3-h)
    return id=>id-id%stride+id%1000-id%gap
  }
  function parking(c,p){
    if(c.open[p]!==undefined)return c.open[p]
    let m=0
    for(const f of thin[p])if(open(c.a,c.g,f,-1))m|=f.rows[0]
    return c.open[p]=m
  }
  const found={}
  let short=false
  function emit(n,out,probe=false,quick=false){
    const a=state(n.a,n.g),u=index(n.u),t=n.t
    const spare=t===o.g&&!quick&&!short
    const [lo,hi]=n.x?bounds.get(n.x):[0,rep.W.length]
    for(let j=lo;j<hi;j++){
      const base=j*extra,z=q[base]
      through(a,u,z[t],z[t+1],spare,(r,b,v,l)=>{
        if(r===skip)return
        through(b,v,z[t+l],z[t+l+1],spare&&l===1,(s,c,y,m)=>{
          if(s===r)return
          stats.visits++
          if((quick||short)&&t===o.g){
            let mask=last(c,y,-1,z[t+2])
            if(c.a.length<=5){
              // The next source can enter after a disjoint parking move.
              for(let e=base;e<base+extra;e++){
                const hit=(mask|parking(c,q[e].at(-1)))&~(1<<s)
                if(hit){
                  if(probe)throw found
                  or(out,100*e+10*r+s,hit)
                }
              }
            }else if(mask&~(1<<s)){
              if(probe)throw found
              for(let e=base;e<base+extra;e++)or(out,100*e+10*r+s,mask&~(1<<s))
            }
            return
          }
          const now=spare&&l+m===2?z[t+2]:-1
          for(let e=base;e<base+extra;e++){
            const mask=last(c,y,now,q[e].at(-1))&~(1<<s)
            if(mask){
              if(probe)throw found
              or(out,100*e+10*r+s,mask)
            }
          }
        })
      })
    }
  }
  function any(n,quick){
    if(!n.children)emit(n,null,true,quick)
    else for(const c of n.children)any(c,quick)
  }
  function positive(n){
    try{
      any(n,true)
      // Only paths still able to spend one lock need another pass.
      function rest(v){
        if(v.t>v.d)return
        if(v.children)for(const c of v.children)rest(c)
        else emit(v,null,true)
      }
      rest(n)
      return false
    }catch(x){
      if(x===found)return true
      throw x
    }
  }
  function union(n,out){
    if(!n.children)emit(n,out)
    else for(const c of n.children)union(c,out)
  }
  // Maximize in a single public block before summing into the parent.
  function visit(n,parent){
    const own=group(n),result=new Map()
    if(!own){
      const wins=new Map()
      union(n,wins)
      for(const [j,v]of wins){
        const id=10*j
        if(parent(id)===parent(id+1))plus(result,parent(id),weights[j%100]*mass[v])
        else for(let mask=v;mask;mask&=mask-1){
          const k=id+31-Math.clz32(mask&-mask)
          plus(result,parent(k),weight(k))
        }
      }
    }else{
      const best=new Map()
      for(const c of n.children)for(const [id,v]of visit(c,own))
        if(v>(best.get(id)||0))best.set(id,v)
      for(const [id,v]of best)plus(result,parent(id),v)
    }
    return result
  }
  return {group,union,positive,emit,score:(n,cheap=false)=>{
    short=cheap
    return visit(n,group(rep.tree)).get(0)||0
  }}
}
export function choose(o,lazy=true){
  const rep=compile(o),stats={exits:rep.stats.leaves}
  if(!rep.tree)return {move:null,method:'empty',stats}
  const ctx=context(o,rep,stats)
  let all=rep.tree.children
  let move=null,score=0
  if(lazy){
    let kept=[]
    for(const [j,c]of all.entries()){
      if(!ctx.positive(c))continue
      kept.push(c)
      if(kept.length===2){
        kept=kept.concat(all.slice(j+1))
        break
      }
    }
    if(kept.length<2)return {move:kept[0]?.move??null,method:kept.length?'witness':'dead',stats}
    all=kept
  }
  if(lazy)return race(all,ctx,stats)
  const costs={}
  for(const c of all){
    const v=ctx.score(c)
    if(v)costs[c.move]=v
    if(v>score){score=v;move=c.move}
  }
  return {move,costs,method:'score',stats}
}

function possible(n){
  if(n.t>n.d)return false
  return !n.children||n.children.some(possible)
}
function race(all,ctx,stats){
  const closed={},lower={}
  const spare=[]
  let high=0,move=null
  for(const c of all){
    if(possible(c)){
      spare.push(c)
      continue
    }
    const v=ctx.score(c)
    closed[c.move]=v
    if(v>high){high=v;move=c.move}
  }
  if(!spare.length)return {move,method:'fixed',stats}
  // Leave a single candidate to the end. Its lower bound can suffice.
  for(const c of spare)lower[c.move]=ctx.score(c,true)
  spare.sort((a,b)=>lower[a.move]-lower[b.move])
  for(const c of spare){
    if(c===spare.at(-1)&&lower[c.move]>=high&&lower[c.move]>0)
      return {move:c.move,method:'lower',stats,closed,lower}
    const v=ctx.score(c)
    closed[c.move]=v
    if(v>high){high=v;move=c.move}
  }
  return {move,method:'exact',stats,closed,lower}
}

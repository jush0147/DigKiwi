// A family is a set of fixed wins and independent choices. A choice
// picks one child family. Sibling factors always use disjoint events.
import {weight,context} from './choose.mjs'
import {compile} from '../last_dig/cut.mjs'
import assert from 'node:assert/strict'

function bucket(m,k,v){
  if(!m.has(k))m.set(k,[])
  m.get(k).push(v)
}
export function join(fixed=[],choices=[]){
  const ids=new Set(fixed)
  for(const c of choices)for(const id of c.ids){
    assert(!ids.has(id))
    ids.add(id)
  }
  return {fixed,choices,ids}
}
export function together(parts){
  return parts.length===1?parts[0]:join(parts.flatMap(f=>f.fixed),parts.flatMap(f=>f.choices))
}
export function either(parts){
  if(parts.length===1)return parts[0]
  const ids=new Set()
  for(const p of parts)for(const j of p.ids)ids.add(j)
  const dom=parts.find(p=>p.fixed.length===ids.size)
  if(dom)return dom
  return {fixed:[],choices:[{parts,ids}],ids}
}

export function build(o){
  const rep=compile(o)
  const ctx=context(o,rep,{})
  function visit(n,parent){
    const m=new Map()
    if(!ctx.group(n)){
      const wins=new Map()
      ctx.union(n,wins)
      for(const [j,v]of wins)for(let mask=v;mask;mask&=mask-1){
        const id=10*j+31-Math.clz32(mask&-mask)
        bucket(m,parent(id),id)
      }
      for(const [k,events]of m)m.set(k,join(events))
    }else{
      const own=ctx.group(n),blocks=new Map()
      for(const c of n.children)for(const [id,v]of visit(c,own))bucket(blocks,id,v)
      for(const [id,options]of blocks)bucket(m,parent(id),either(options))
      for(const [k,parts]of m)m.set(k,together(parts))
    }
    return m
  }
  const arms={}
  if(rep.tree)for(const c of rep.tree.children){
    const f=visit(c,ctx.group(rep.tree)).get(0)
    if(f)arms[c.move]=f
  }
  return arms
}

export function sum(ids,price=weight){
  let n=0
  for(const j of ids)n+=price(j)
  return n
}
export function best(f,price=weight){
  let score=sum(f.fixed,price)
  const list=[]
  for(const choice of f.choices){
    let opt=null
    for(const p of choice.parts){
      const v=best(p,price)
      if(!opt||opt.score<v.score)opt=v
    }
    score+=opt.score
    list.push(opt.ids)
  }
  return {ids:list.length?f.fixed.concat(...list):f.fixed,score}
}

// Components of the bipartite intersection graph of independent
// choices. A fixed event on one side can meet just one choice on
// the other side. Put fixed-only terms in their own block.
function split(a,b){
  const left=a.choices,right=b.choices,n=left.length+right.length
  const par=Array.from({length:n+1},(_,i)=>i)
  function root(i){while(i!==par[i])i=par[i];return i}
  function connect(i,j){par[root(i)]=root(j)}
  const owner=new Map()
  for(const [i,c]of left.entries())for(const id of c.ids)owner.set(id,i)
  for(const [j,c]of right.entries())for(const id of c.ids){
    const k=left.length+j
    if(owner.has(id))connect(owner.get(id),k)
    owner.set(id,k)
  }
  const blocks=new Map()
  function block(i){
    const k=root(i)
    if(!blocks.has(k))blocks.set(k,[[],[],[],[]])
    return blocks.get(k)
  }
  for(const [i,c]of left.entries())block(i)[1].push(c)
  for(const [j,c]of right.entries())block(j+left.length)[3].push(c)
  for(const id of a.fixed)block(owner.get(id)??n)[0].push(id)
  for(const id of b.fixed)block(owner.get(id)??n)[2].push(id)
  return blocks.size===1?null:Array.from(blocks.values(),([u,c,v,d])=>[join(u,c),join(v,d)])
}

export function gap(a,b,k=2,limit=50000){
  // Maximize the challenger's lead. The favorable corner for a
  // specific challenger Q pays k on Q, 1 elsewhere.
  let nodes=0,breaks=0,prunes=0,branches=0
  function solve(a,b){
    if(++nodes>limit)throw Error('component budget')
    if(a.choices.length&&b.choices.length){
      const blocks=split(a,b)
      if(blocks){
        breaks++
        const pieces=blocks.map(([p,q])=>solve(p,q))
        return {score:pieces.reduce((s,z)=>s+z.score,0),ids:pieces.flatMap(z=>z.ids)}
      }
    }
    // Fix one feasible response P. This bounds the challenger's gain
    // even against the optimal response to the corner.
    let p=best(a),max=-Infinity,witness=[],upper=Infinity
    for(let turn=0;turn<3;turn++){
      const fixed=new Set(p.ids)
      const q=best(b,j=>weight(j)*(fixed.has(j)?1:k))
      upper=Math.min(upper,q.score-sum(p.ids))
      const high=new Set(q.ids)
      p=best(a,j=>weight(j)*(high.has(j)?k:1))
      const achieved=k*sum(q.ids)-p.score
      if(achieved>max){max=achieved;witness=q.ids}
      assert(max<=upper)
      if(max===upper){
        prunes++
        return {score:max,ids:witness}
      }
    }
    assert(b.choices.length&&a.choices.length)
    branches++
    const opts=b.choices.slice().sort((c,d)=>c.ids.size-d.ids.size)
    const last=opts.pop()
    for(const part of last.parts){
      const z=solve(a,join(b.fixed.concat(part.fixed),opts.concat(part.choices)))
      if(z.score>max){max=z.score;witness=z.ids}
      if(max===upper)break
    }
    return {score:max,ids:witness}
  }
  const z=solve(a,b)
  const high=new Set(z.ids),price=j=>weight(j)*(high.has(j)?k:1)
  assert.equal(best(b,price).score-best(a,price).score,z.score)
  return {...z,nodes,breaks,prunes,branches}
}

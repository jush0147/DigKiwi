// Exact rational variant of policies.mjs's integer gap. Frozen code
// stays unchanged. Split, then compare the scaled integer objectives.
import {join,best,sum} from './policies.mjs'
import {weight} from './choose.mjs'
import assert from 'node:assert/strict'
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

function scaled(a,b,[n,d],limit=12000){
  assert(Number.isSafeInteger(n*(sum(a.ids)+sum(b.ids))))
  // Maximize the challenger's lead. The favorable corner for a
  // specific challenger Q pays n on Q, d elsewhere.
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
      const q=best(b,j=>weight(j)*(fixed.has(j)?d:n))
      upper=Math.min(upper,q.score-d*sum(p.ids))
      const high=new Set(q.ids)
      p=best(a,j=>weight(j)*(high.has(j)?n:d))
      const achieved=n*sum(q.ids)-p.score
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
  const high=new Set(z.ids),price=j=>weight(j)*(high.has(j)?n:d)
  assert.equal(best(b,price).score-best(a,price).score,z.score)
  return {...z,nodes,breaks,prunes,branches}
}

function gcd(a,b){return b===0?a:gcd(b,a%b)}
function ratio(a,b){
  const g=gcd(a,b)
  return [a/g,b/g]
}
function below([n,d],[p,q]){
  assert(Number.isSafeInteger(n*q)&&Number.isSafeInteger(p*d))
  return n*q<p*d
}
// First possible loss to a given successful set. At an intersection,
// ask whether another response is strictly better at that price.
// The ratio then increases strictly until the envelope is met.
function contact(a,ids){
  const q=new Set(ids),w=sum(ids)
  let n=1,d=1
  for(let j=0;j<100;j++){
    assert(Number.isSafeInteger(n*(sum(a.ids)+w)))
    const p=best(a,h=>weight(h)*(q.has(h)?n:d))
    if(p.score===n*w)return [n,d]
    assert(p.score>n*w)
    const both=sum(p.ids.filter(h=>q.has(h)))
    assert(w>both) // Called only after a strict loss somewhere.
    const r=ratio(sum(p.ids)-both,w-both)
    assert(below([n,d],r))
    ;[n,d]=r
  }
  throw Error('response budget')
}

export function adjustable(a,arms,proof){
  let top=[1,0],steps=0,nodes=0
  const ask=(b,k)=>{
    const z=scaled(a,b,k)
    steps++
    nodes+=z.nodes
    return z
  }
  for(const [k,p]of Object.entries(proof.rows)){
    if(p.type==='fixed'||p.type==='covered')continue
    assert(p.type!=='unknown')
    const b=arms[k]
    let q
    if(p.type==='outside'){
      // The selected challenger contains an event outside the whole
      // response family. No policy can include this challenger.
      q=best(b,j=>j===p.single?1:0)
      assert(q.ids.includes(p.single))
    }else{
      q=ask(b,p.type==='factor2'?[2,1]:[Math.floor(proof.base/256)+1,1])
      assert(q.score>0)
    }
    const threshold=contact(a,q.ids)
    if(below(threshold,top))top=threshold
    // Higher or equal prior thresholds remain safe after lowering top.
    for(let i=0;;i++){
      if(i===100)throw Error('price budget')
      const z=ask(b,top)
      if(z.score<=0)break
      const r=contact(a,z.ids)
      assert(below(r,top))
      top=r
    }
  }
  assert.equal(top[1]===0,proof.universal)
  assert.equal(below(top,[2,1]),proof.flex>0)
  return {flex:top,steps,nodes}
}

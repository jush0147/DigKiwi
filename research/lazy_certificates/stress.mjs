// Vary the value of winning each world in [1,2] times its rounded
// mass, then ask whether *any* nonnegative prices can reverse the move.
import assert from 'node:assert/strict'
import {weight} from './choose.mjs'
import {build,best,sum,gap} from './policies.mjs'
const price=set=>j=>weight(j)*(set.has(j)?2:1)
const counter=set=>j=>weight(j)*(set.has(j)?1:2)
const supports=(a,ids)=>best(a,j=>ids.has(j)?1:0).score===ids.size
const missing=(a,b)=>{for(const j of b.ids)if(!a.ids.has(j))return j;return null}

function contains(a,b,p,limit){
  const single=missing(a,b)
  if(single!==null)return {type:'outside',single}
  if(supports(a,b.ids))return {type:'fixed'}
  // Any missing event has mass at least 16*16. Prices M vs 1
  // separate any unsupported set without exceeding safe integers.
  const k=Math.floor(p/256)+1
  assert(Number.isSafeInteger(k*(sum(a.ids)+sum(b.ids))))
  try{
    const z=gap(a,b,k,limit)
    return {type:z.score>0?'incompatible':'covered',nodes:z.nodes}
  }catch(e){
    if(e.message!=='component budget')throw e
    return {type:'unknown'}
  }
}

function testPair(a,q1,q2){
  const x=new Set(q1),y=new Set(q2)
  const total=2*(sum(x)+sum(y))
  const achievable=best(a,j=>weight(j)*(2+x.has(j)+y.has(j))).score
  if(achievable<total)return {total,achievable}
}

// Search for *two* corners that no single precommitted policy can defend.
// These conditions are sufficient. Failure of the search proves nothing.
function conflict(a,others,p,save){
  const pool=[]
  for(const [move,b]of others){
    const q1=best(b,counter(new Set(p.ids))).ids
    const candidates=[q1,best(b).ids,best(b,counter(new Set(q1))).ids]
    for(const q of candidates){
      for(const [m,z]of pool){
        const found=testPair(a,z,q)
        if(found){
          if(save)save({m,z,move,q,...found})
          return {moves:[m,move],...found}
        }
      }
      pool.push([move,q])
    }
  }
  return null
}
export function stress(o,costs,save=null,limit=3000){
  const arms=build(o),keys=Object.keys(arms)
  assert.deepEqual(keys,Object.keys(costs))
  const first=keys.find(k=>costs[k]===Math.max(...Object.values(costs)))
  const a=arms[first],p=best(a)
  assert.equal(p.score,costs[first])
  const others=Object.entries(arms).filter(([k])=>k!==first)
  const all=new Set(),rows={}
  const live=new Set(p.ids)
  let fixed=-Infinity,flex=-Infinity,unresolved=false
  for(const [k,b]of others){
    for(const j of b.ids)all.add(j)
    assert.equal(best(b).score,costs[k])
    const held=best(b,counter(live)).score-p.score
    fixed=Math.max(fixed,held)
    let adaptive=null,nodes=0,branches=0
    try{
      const z=gap(a,b,2,limit)
      adaptive=z.score
      nodes=z.nodes
      branches=z.branches
      assert(adaptive<=held)
      flex=Math.max(flex,adaptive)
    }catch(e){
      if(e.message!=='component budget')throw e
      unresolved=true
    }
    const proof=adaptive>0?{type:'factor2'}:contains(a,b,p.score,limit)
    rows[k]={held,adaptive,nodes,branches,...proof}
  }
  const types=Object.values(rows).map(z=>z.type)
  const universal=types.some(t=>['outside','incompatible','factor2'].includes(t))?false:types.includes('unknown')?null:true
  const fixedAll=supports(a,all)
  const pair=!unresolved&&flex<=0&&fixed>0?conflict(a,others,p,save):null
  if(fixedAll)assert(universal!==false)
  return {first,base:p.score,fixed,flex:unresolved?null:flex,universal,fixedAll,pair,rows}
}

import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {replay} from '../attainable/motion.mjs'
import {start,position} from './positions.mjs'
import {A,B,paths} from './enumerate.mjs'

// No bitsets. Generate the whole alternative bag in lexical type order,
// then optimize by backward induction on a trie of physical action prefixes.
function suffixes(s){
  if(s.length===6)return [s]
  return [...'IOTSZJL'].filter(p=>!s.includes(p)).flatMap(p=>suffixes(s+p))
}
const K=[4,5,6,7,8,9]
const scores=row=>K.map(k=>row.filter(c=>c&&c.d>=k).length)
const sum=row=>row.reduce((s,c)=>s+(c?.d||0),0)
function choose(list,t,groups,guard=false){
  // A unit improvement in six beats all possible differences in total depth.
  const utility=c=>c ? c.d-3+Number(guard&&c.d>=6)*10000 : 0
  const best=Array(720).fill(null)
  if(t===5){
    for(const c of list)for(let i=c.begin;i<c.end;i++)
      if(!best[i]||best[i].d<c.d)best[i]=c
    return best
  }
  const branches=new Map()
  for(const c of list){
    const key=c.route[t]||'end'
    if(!branches.has(key))branches.set(key,[])
    branches.get(key).push(c)
  }
  for(const rows of branches.values()){
    const next=choose(rows,t+1,groups,guard)
    for(const [i,j] of groups[t]){
      let delta=0
      for(let k=i;k<j;k++)delta+=utility(next[k])-utility(best[k])
      if(delta>0)for(let k=i;k<j;k++)best[k]=next[k]
    }
  }
  return best
}

function decode(tag){
  const [p,y,...rows]=tag.split('/')
  const f=forms[p].find(f=>f.rows.join('/')===rows.join('/'))
  assert(f)
  return [types.indexOf(p),f.r,f.x,+y]
}

// A route used for one future may not reveal it through earlier buttons.
export function execute(v,u,all,chosen){
  const moves=new Map(),routes={},board=start(v,v.h,u)
  let locks=0
  for(const [i,word]of all.entries()){
    const {route,d}=chosen[i]
    const {steps}=replay(board,word.slice(1),route.map(decode),false)
    assert(steps&&steps.length<=d+2)
    assert.equal(steps.reduce((s,r)=>s+r.digs,0),d)
    assert.equal(steps.at(-1).digs,1)
    for(const [t,s]of steps.entries()){
      const id=t+'/'+word.slice(0,t+1)
      if(!moves.has(id))moves.set(id,s.keys)
      assert.deepEqual(moves.get(id),s.keys)
      assert(s.keys.length<=40&&s.keys.at(-1)==='HD')
    }
    locks+=steps.length
    routes[word]=steps.map(s=>s.keys)
  }
  return {locks,routes}
}

export function study(u){
  const v=position('wide21',0)
  const all=suffixes(u)
  const ranges=new Map(),groups=[]
  for(let t=0;t<6;t++){
    const g=[]
    for(let i=0;i<all.length;){
      let j=i+1
      const prefix=all[i].slice(0,t+1)
      while(j<all.length&&all[j].startsWith(prefix))j++
      ranges.set(prefix,[i,j])
      g.push([i,j])
      i=j
    }
    groups.push(g)
  }
  const lists={[A]:[],[B]:[]},other={}
  const count=paths(v,u,(d,word,route)=>{
    const [begin,end]=ranges.get(word)
    const key=route[0]
    if(!lists[key]){
      assert(d<=5)
      if(d===5){
        other[key]??=new Set()
        for(let i=begin;i<end;i++)other[key].add(i)
      }
    }else lists[key].push({d,route,begin,end})
  })
  const result={u,h:v.h,count,otherFive:Object.fromEntries(Object.entries(other).map(([k,s])=>[k,s.size])),cases:{}}
  for(const [key,list]of Object.entries(lists)){
    const oracle=choose(list,5,groups)
    const legal=choose(list,1,groups) // first move is fixed
    const upper=scores(oracle),totals=scores(legal)
    const loss=sum(oracle)-sum(legal)
    const labels=row=>row.map(c=>c?.d||0).join('')
    const policy=execute(v,u,all,legal)
    result.cases[key]={upper,totals,loss,oracle:labels(oracle),actual:labels(legal),...policy}
    if(loss){
      const short=choose(list,1,groups,true)
      assert.equal(scores(short)[2],upper[2])
      result.guard6={key,totals:scores(short),actual:labels(short),...execute(v,u,all,short)}
    }
  }
  return result
}

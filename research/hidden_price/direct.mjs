// Scalar cross-check. Independently search for the second hidden dig
// from the initial state. No first-target trie or Pareto search.
// This shares the board, shape, source and physical movement primitives.
import {matrix,lock} from '../exit_control/paths.mjs'
import {open} from '../first_split/engine.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {words,weight} from './routes.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
const digs=Object.fromEntries([...types].map(c=>[c,Array.from({length:10},(_,i)=>forms[c].filter(f=>f.rows[0]===1<<i))]))
function solve(o){
  const {a,g:G,H,q,r,pool,rem}=matrix(o)
  const bag=words(pool,G-3)
  const path=[],memo=new Map()
  const node=()=>({children:new Map(),scenarios:new Map()})
  const root=node()
  let visits=0,paths=0
  function valid(m){
    if(m.ok!==undefined)return m.ok
    const {a,g,h,c,p,f,y}=m
    if(!spawn(a,g,h,c)||!spawn(a,g,h,p))return m.ok=false
    if(open(a,g,f,y))return m.ok=true
    const k=[g,h,p,f.r,f.x,y,...a].join()
    if(!memo.has(k))memo.set(k,distance(a,g,h,f,y,false))
    return m.ok=memo.get(k)+Number(p!==c)<=40
  }
  function save(w,R,S){
    if(!path.every(valid))return
    paths++
    let n=root
    // One decision node per public history, then a branch per action.
    for(const [i,m]of path.entries()){
      const id=w.slice(0,i)+(m.reveals>0?R:'?')+(m.reveals>1?S:'?')
      if(!n.children.has(id))n.children.set(id,new Map())
      const moves=n.children.get(id)
      if(!moves.has(m.key))moves.set(m.key,node())
      n=moves.get(m.key)
    }
    n.scenarios.set(w+R+S,weight(R)*weight(S)*272/(18-weight(R)))
  }
  function visit(a,g,held,d,w,R,S){
    visits++
    const j=path.length
    if(d===G+2){for(const full of bag)if(full.startsWith(w))save(full,R,S);return}
    if(j>=6&&j===6+w.length){
      for(const c of new Set(bag.filter(b=>b.startsWith(w)).map(b=>b.at(w.length))))
        visit(a,g,held,d,w+c,R,S)
      return
    }
    if(d===G&&R===null){
      for(let i=0;i<10;i++)if(i!==H.at(-1))visit(a,g,held,d,w,i,S)
      return
    }
    if(d===G+1&&S===null){
      for(let i=0;i<10;i++)if(i!==R)visit(a,g,held,d,w,R,i)
      return
    }
    const h=d===G?R:d===G+1?S:H[d],c=j<6?q[j]:w[j-6]
    const free=j===d
    for(const p of new Set([c,held])){
      for(let y=-1;y<=(free?a.length:-1);y++){
        for(const f of y<0?digs[p][h]:forms[p]){
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          path.push({a,g,h,c,p,f,y,reveals:g+d-G,key:[p,f.r,f.x,y].join()})
          visit(b[0],b[1],p===c?held:c,d+Number(y<0),w,R,S)
          path.pop()
        }
      }
    }
  }
  function score(n){
    let total=0
    for(const v of n.scenarios.values())total+=v
    for(const moves of n.children.values()){
      let best=0
      for(const c of moves.values())best=Math.max(best,score(c))
      total+=best
    }
    return total
  }
  visit(a,G,r,0,'',null,null)
  return {visits,paths,wins:score(root)}
}
for(const r of readFileSync(process.argv[2],'utf8').trim().split('\n').map(JSON.parse)){
  const f='blind/'+String(r.i).padStart(2,'0')+'.jsonl.gz'
  const o=JSON.parse(gunzipSync(readFileSync(f)).toString().split('\n')[r.t]).observation
  const z=solve(o)
  assert.equal(z.wins,r.scores.NEL[2])
  console.log(JSON.stringify({i:r.i,t:r.t,...z}))
}

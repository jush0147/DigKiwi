// Deliberately withhold the two new unknown letters until k moves have
// been fixed. Can a single prefix keep *each* world's eight-lock optimum?
import {matrix,witness} from '../exit_control/paths.mjs'
import {key,moves,legal} from '../return_path/paths.mjs'
import {readFileSync} from 'node:fs'
import {query} from './prefix.mjs'
import assert from 'node:assert/strict'
const data=JSON.parse(readFileSync('results/reveal.json'))
const roots=JSON.parse(readFileSync('results/choices.json'))
function search(o,arm,goals,k){
  if(k===2)return {k,checked:1,tests:0,states:1,policies:Object.fromEntries(Object.entries(goals).map(([xy,w])=>[xy,w.keys]))}
  const z=matrix(o)
  const [d,g,r,...cap]=arm.end.split('/')
  const target=Object.entries(goals).map(([xy,v])=>[xy,v.scores.at(-1)])
  target.sort((a,b)=>b[1]-a[1])
  const seen=new Set()
  let checked=0,tests=0
  function dfs(s){
    if(target[0][1]-s.d>8-s.t)return
    const id=s.t+'@'+key(s)
    if(seen.has(id))return
    seen.add(id)
    if(s.t===k){
      checked++
      const paths={}
      for(const [xy,goal]of target){
        const q=[...z.q,...xy]
        const v=query({...z,q},[s],8,goal)
        tests++
        if(!v.route)return
        paths[xy]=v.route
      }
      return Object.fromEntries(Object.entries(paths).map(([xy,route])=>[xy,witness(o,route,xy)]))
    }
    // Any viable shared prefix must in particular retain the hardest
    // single world's target. Remove a branch as soon as this fails.
    if(s.t>=3){
      const [xy,goal]=target[0]
      if(!query({...z,q:[...z.q,...xy]},[s],8,goal).route)return
    }
    const spare=8-s.t+s.d-target[0][1]
    for(const b of moves(z,s)){
      if(!spare&&b.d===s.d)continue
      if(!legal(z,s,b))continue
      const w=dfs({...b,pair:[...s.pair,b.step]})
      if(w)return w
    }
  }
  const policies=dfs({a:cap.map(Number),g:+g,d:+d,r,t:2,pair:arm.steps})
  return {k,checked,tests,states:seen.size,policies}
}
const result=[]
for(const [j,root]of roots.entries())for(const i of [0,[5,1,2,1][j]]){
  const row=data.find(d=>d.t===root.t&&d.i===i)
  const out=[]
  for(let k=6;k>=2;k--){
    const v=search(root.o,root.arms[i],row.paths,k)
    out.push(v)
    console.error(root.t,i,k,v.checked,!!v.policies)
    if(v.policies)break
  }
  assert(out.at(-1).policies)
  result.push({t:root.t,i,out})
}
console.log(JSON.stringify(result))

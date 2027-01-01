// Re-solve each exam input in isolation. Do not use its game prefix, seed,
// witness paths or the candidate answer, even to select opening moves.
import {readFileSync} from 'node:fs'
import {matrix,lock} from '../exit_control/paths.mjs'
import {open} from '../first_split/engine.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {words,weight} from '../hidden_price/routes.mjs'
import assert from 'node:assert/strict'
const thin=Object.fromEntries([...types].map(c=>[c,Array.from({length:10},(_,i)=>forms[c].filter(f=>f.rows[0]===1<<i))]))
function solve(o){
  const {a,g:G,H,q,r,pool,rem:D}=matrix(o)
  const U=Math.max(0,D+1-6),W=words(pool,U)
  const count=D-G
  assert(count===1||count===2)
  const unit=W.length*(18-weight(H.at(-1)))*(count===2?272:1)
  const route=[],tree=new Map(),memo=new Map()
  const ensure=(m,k)=>{if(!m.has(k))m.set(k,new Map());return m.get(k)}
  function valid(step){
    if(step.ok!==undefined)return step.ok
    const {a,g,h,f,p,c,y}=step
    if(!spawn(a,g,h,c)||!spawn(a,g,h,p))return step.ok=false
    if(open(a,g,f,y))return step.ok=true
    const key=[g,h,c,p,f.r,f.x,y,...a].join()
    if(!memo.has(key))memo.set(key,distance(a,g,h,f,y,false)+Number(c!==p)<=40)
    return step.ok=memo.get(key)
  }
  function finish(w,tail){
    const m=weight(tail[0])*(count===1?1:weight(tail[1])*272/(18-weight(tail[0])))
    let node=tree
    for(const [j,st]of route.entries()){
      const move=ensure(node,st.id)
      const id=w.slice(0,j+1)+'/'+tail.slice(0,st.seen).join('')
      if(st.seen>=count&&j+1>=U){
        const old=move.get(id)
        assert(!old||old[1]===m)
        move.set(id,[route.length===D?m:old?.[0]||0,m])
        return
      }
      node=ensure(move,id)
    }
    throw Error('unrevealed target')
  }
  function visit(a,g,u,d,w,tail){
    const t=route.length
    if(d===D){
      if(route.every(valid))for(const z of W)if(z.startsWith(w))finish(z,tail)
      return
    }
    if(d===G+tail.length){
      for(let x=0;x<10;x++)if(x!==(tail.at(-1)??H.at(-1)))visit(a,g,u,d,w,[...tail,x])
      return
    }
    if(t===6+w.length){
      const allowed=new Set(W.filter(z=>z.startsWith(w)).map(z=>z[w.length]))
      for(const x of allowed)visit(a,g,u,d,w+x,tail)
      return
    }
    const h=d<G?H[d]:tail[d-G],c=t<6?q[t]:w[t-6]
    for(const p of new Set([c,u])){
      for(let y=-1;y<=(t===d?a.length:-1);y++){
        for(const f of y<0?thin[p][h]:forms[p]){
          const next=lock(a,g,h,f,y,D-d)
          if(!next)continue
          const dug=d+Number(y<0)
          const id=4096*types.indexOf(p)+512*f.r+32*f.x+y+1
          route.push({a,g,h,c,p,f,y,id,seen:dug+next[1]-G})
          visit(...next,p===c?u:c,dug,w,tail)
          route.pop()
        }
      }
    }
  }
  visit(a,G,r,0,'',[])
  const head={}
  function backup(node){
    if(Array.isArray(node))return node
    let hi=[0,0]
    for(const [move,edges]of node){
      let pair=[0,0]
      for(const child of edges.values()){
        const v=backup(child)
        pair=pair.map((a,i)=>a+v[i])
      }
      if(node===tree)head[move]=pair
      hi=hi.map((a,i)=>Math.max(a,pair[i]))
    }
    return hi
  }
  backup(tree)
  const legal=[]
  for(const p of new Set([q[0],r])){
    for(let y=-1;y<=a.length;y++)for(const f of y<0?thin[p][H[0]]:forms[p]){
      if(lock(a,G,H[0],f,y,D)&&valid({a,g:G,h:H[0],f,p,c:q[0],y}))
        legal.push(4096*types.indexOf(p)+512*f.r+32*f.x+y+1)
    }
  }
  assert(Object.keys(head).every(k=>legal.includes(+k)))
  return {unit,head,legal:legal.sort((a,b)=>a-b)}
}
const dir=process.argv[2]||'results'
const data=JSON.parse(readFileSync(dir+'/questions.json')).map(({observation:o})=>solve(o))
const answers=JSON.parse(readFileSync(dir+'/answers.json'))
assert.equal(answers.length,data.length)
for(const [j,{unit,head}]of data.entries()){
  const ans=answers[j]
  assert.deepEqual(Object.keys(head),ans.moves.map(m=>String(m.key)))
  for(const m of ans.moves)assert.deepEqual(head[m.key].map(x=>x*ans.unit),[m.early*unit,m.late*unit])
}
console.log(JSON.stringify(data,null,2))

import {readFileSync} from 'node:fs'
import {flux,lines} from '../separate/archive.mjs'
import {enumerate,summary,plan} from './routes.mjs'
import {move,spawn,cells} from '../../deploy/physics.mjs'
import {normalize,witness} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'
const r=JSON.parse(readFileSync('results/source.json'))
export function action(o,keys){
  const p=keys.reduce((a,k)=>move(o,a,k),spawn(o.rows,o.current))
  return normalize(o,{piece:p.piece,rotation:p.r,
    column:Math.min(...cells(p).map(c=>c[1])),row:Math.min(...cells(p).map(c=>c[0]))})
}

export function example(name,t){
  if(name==='Wide'){
    const o=r.obs[t-114]
    return {name,t,L:159-t,o,id:action(o,r.trace[t-114]),tail:r.q.slice(t-114+6)}
  }
  if(name==='Flux'){
    const o=flux[t].observation
    return {name,t,L:159-t,o,id:normalize(o,flux[t].decision),
      tail:flux.slice(t+1).map(v=>v.observation.next[4]).join('')}
  }
  const g=lines('../return_path/blind/'+name.slice(5)+'.jsonl.gz'),o=g[t].observation
  return {name,t,L:7,o,id:normalize(o,g[t].decision),tail:g.slice(t+1).map(v=>v.observation?.next[4]??'').join('')}
}
function details(v){
  const {o,id,L,tail}=v
  const p=enumerate(o,L),s=summary(p)
  const actual=tail.slice(0,p.u)
  assert(p.bag.includes(actual))
  const index=p.bag.indexOf(actual)
  const policy=plan(p),all=plan(p,{oracle:true})
  const branch=plan(p,{first:id})
  const hits=new Map()
  for(const [k,{steps}]of p.list.entries()){
    const key=steps[0].join('/')
    if(!hits.has(key))hits.set(key,plan(p,{first:key}))
  }
  const scripts=Object.fromEntries([...hits].map(([key,vv])=>[key,
    vv.map(({i,j})=>({i,j,keys:witness(o,p.list[i].steps,p.bag[j])}))]))
  const byNext=Object.fromEntries([...p.pool].map(x=>[x,branch.filter(v=>p.bag[v.j][0]===x).length]))
  return {name:v.name,t:v.t,o,id,actual,possible:all.some(v=>v.j===index),chosen:branch.length,
    best:policy.length,byNext,...s,problem:p,scripts}
}
if(import.meta.filename===process.argv[1]){
  const all=[]
  for(const [name,start,end]of [['Wide',147,155],['Flux',150,158],['Panel55',183,183],['Panel33',176,176]]){
    for(let t=start;t<=end;t++){
      const x=details(example(name,t))
      console.error(name,t,x.id,x.actual,x.worlds,x.best,x.chosen,x.possible,x.routes)
      all.push(x)
    }
  }
  console.log(JSON.stringify(all))
}

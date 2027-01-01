// Post-trial two-deadline Pareto backup at the observed start 14 state.
// Every selected plan is a sparse set of winning word -> script pairs.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {gunzipSync} from 'node:zlib'
import {enumerate} from '../lifeline/routes.mjs'
import {compile} from './buttons.mjs'
const tr=gunzipSync(readFileSync('blind/14.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const o=tr[189].observation
const {list,bag,stats}=enumerate(o,9)
const digest=createHash('sha256').update(list.map(r=>r.steps.flat().join(',')+'|'+r.indices.join(',')).sort().join('\n')+'\n').digest('hex')
const leaf=new Map()
const add=(map,k,init)=>{if(!map.has(k))map.set(k,init());return map.get(k)}
for(const [i,r]of list.entries()){
  const k=r.steps.slice(0,3).map(a=>a.join('/')).join(' ')
  const picks=add(leaf,k,()=>new Map())
  for(const j of r.indices){
    if(!picks.has(j)||list[picks.get(j)].steps.length>r.steps.length)picks.set(j,i)
  }
}
function pareto(arr){
  arr.sort((a,b)=>b.early-a.early||b.all-a.all)
  let n=-1
  return arr.filter(p=>{
    if(n>=p.all)return false
    n=p.all
    return true
  })
}
function plus(a,b){
  return pareto(a.flatMap(x=>b.map(y=>({early:x.early+y.early,all:x.all+y.all,
                                         play:x.play.concat(y.play)}))))
}
const zero={early:0,all:0,play:[]}
let layer=new Map()
for(const [stem,picks]of leaf){
  const table=add(layer,stem,()=>new Map())
  for(const [j,i]of picks)table.set(bag[j],[{early:+(list[i].steps.length<=8),all:1,play:[[j,i]]}])
}
const perFirst=[]
for(let t=3;t>=1;t--){
  const next=new Map()
  for(const [stem,table]of layer){
    const prev=stem.split(' ').slice(0,-1).join(' ')
    const out=add(next,prev,()=>new Map()),totals=new Map()
    for(const [w,p]of table){
      const prefix=w.slice(0,-1)
      totals.set(prefix,plus(totals.get(prefix)??[zero],p))
    }
    for(const [w,p]of totals){
      out.set(w,pareto((out.get(w)??[]).concat(p)))
      if(t===1)perFirst.push({stem,points:p.map(({early,all})=>[early,all])})
    }
  }
  layer=next
}
const cache=new Map()
const frontier=layer.get('').get('').map(({early,all,play})=>{
  const wins=play.map(([j,i])=>{
    const word=bag[j],path=list[i].steps,script=compile(o,word,path,cache)
    return {word,path,...script}
  })
  return {early,all,wins}
})
console.log(JSON.stringify({stats,digest,perFirst,frontier}))

// Exhaust all paths for the three disputed scenarios in game 47,
// dropping the requirement to solve the other orders.
import {engine,types} from './routes.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
const o=JSON.parse(gunzipSync(readFileSync('blind/wide.jsonl.gz')).toString().split('\n')[47])[171].observation
const e=engine(o)
e.start(false)
function supply(word){
  const j=e.z.words.indexOf(word.slice(0,4)),l=types.indexOf(word[4])
  return e.rows.O.filter(r=>(r.mask&(1<<j))&&e.extra(r)[l])
}
const labels=['ITOZI','ITZOT','ITZOS'],sets=labels.map(supply)
const levels=[]
for(let n=1;n<=5;n++){
  const a=sets.map(v=>new Set(v.map(r=>r.path.slice(0,n).join())))
  levels.push({n,prefixes:a.map(s=>s.size),
               overlaps:a.slice(1).map(b=>[...a[0]].filter(x=>b.has(x)).length)})
}
const stems=sets.map(a=>[...new Set(a.map(v=>v.path.slice(0,3).join()))])
import {solve} from './decide.mjs'
import assert from 'node:assert/strict'
// Diagnostic only. Keep every information set intact except for the
// third decision after IT. Grant ONE extra bit there, pricing it exactly.
const t=solve(e,e.rows.O)
const w=e.z.words.indexOf('ITOZ')
assert(w%2===0&&e.z.words[w+1]==='ITZO')
function score(split){
  let best=-1
  for(const A of t.arcs.values()){
    if(!A.value)continue
    let total=0
    for(let j=0;j<4;j++){
      let current=-1
      for(const B of A.arcs.values()){
        if(!B.value)continue
        const values=B.value.slice(3*j,3*j+3)
        const pos=w/2-3*j
        if(split&&pos>=0&&pos<3){
          // Recompute even third actions discarded as infeasible for
          // both orders together. Grant each order its own third action.
          const local=[]
          for(const id of [w,w+1]){
            let v=-1
            for(const C of B.arcs.values())for(const P of C.arcs.values()){
              const ok=P.rows.filter(r=>r.mask&1<<id)
              if(ok.length)v=Math.max(v,[...types].filter((_,l)=>ok.some(r=>e.extra(r)[l])).length)
            }
            local.push(v)
          }
          values[pos]=local.includes(-1)?-1:local[0]+local[1]
        }
        if(!values.includes(-1))current=Math.max(current,values.reduce((x,y)=>x+y))
      }
      if(current<0){total=-1;break}
      total+=current
    }
    best=Math.max(best,total)
  }
  return best
}
const legal=score(false),early=score(true)
assert.equal(legal,t.value[0])
assert(levels[2].overlaps.every(n=>n===0))
console.log(JSON.stringify({labels,counts:sets.map(x=>x.length),levels,stems,legal,early},null,2))

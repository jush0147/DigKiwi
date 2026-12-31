// A constructive universal alternative. No tape or W placements.
import {matrix,lock} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {open} from '../first_split/engine.mjs'
import {spawn,distance} from '../lifeline/floor.mjs'
import {bound} from '../shortfall/quick.mjs'
import {replay} from '../attainable/motion.mjs'
import {known} from './correct.mjs'
import {supply} from './late.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const dig=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
function attempt({i,o,k,lower}){
  const {a:A,q,r:R,g:G,H,rem,pool}=matrix(o)
  const L=Math.min(9,lower-1), D=k+1
  const report={game:i,t:o.locked,k,lower,L,nodes:0,tries:0}
  if(L<8)return report
  const words=[...new Set(supply(pool).bag.map(w=>w.slice(0,L-6)))]
  // Fill unused preview slots with a consistent extension for matrix().
  const preview=new Map(words.map(w=>{
    let u=pool,s=''
    for(let j=0;j<6;j++){
      const p=w[j]??u[0]
      assert(u.includes(p))
      s+=p
      u=u.replace(p,'')||types
    }
    return [w,[...s.slice(1)]]
  }))
  const path=[],seen=new Set()
  function reply(a,g,r,d){
    const key=[g,r,d,...a].join()
    if(seen.has(key))return
    seen.add(key)
    const h=H.slice(d,d+g)
    while(h.length<g)h.push((h.at(-1)+1)%10)
    const rows=[...h.reverse().map(x=>1023^(1<<x)),...a,...Array(20-g-a.length).fill(0)]
    const answers={}
    report.tries++
    for(const word of words){
      const b={rows,remaining:rem-d,garbage_rows:g,hold:r,locked:o.locked+6,current:word[0],next:preview.get(word)}
      const v=known(b,D-d,L-6)
      if(!v)return
      answers[word]=v
    }
    const table={}
    for(const [word,suffix]of Object.entries(answers)){
      const {steps}=replay(o,word,path.concat(suffix),false)
      assert(steps&&steps.every(s=>s.keys.length<=40))
      const digs=steps.flatMap((s,j)=>s.digs?[j+1]:[])
      assert(digs.length===D&&digs.at(-2)>6&&digs.at(-1)<lower)
      const keys=steps.map(s=>s.keys)
      if(!report.prefix)report.prefix=keys.slice(0,6)
      assert.deepEqual(report.prefix,keys.slice(0,6))
      table[word]=keys.slice(6)
    }
    report.replies=table
    return true
  }
  function search(a,g,r,t,d){
    if(++report.nodes>50000)return
    const h=H[d],room=L-t-(D-d)
    if(bound({a,h:1<<h})>room)return
    if(t===6)return reply(a,g,r,d)
    const cur=q[t]
    if(!spawn(a,g,h,cur))return
    for(let y=-1;y<=(room?a.length:-1);y++)for(const p of cur===r?[cur]:[cur,r]){
      if(!spawn(a,g,h,p))continue
      for(const f of y===-1?dig[p][h]:forms[p]){
        if(y===-1&&d===k-1)continue
        const b=lock(a,g,h,f,y,rem-d)
        if(!b)continue
        if(!open(a,g,f,y)&&!(distance(a,g,h,f,y,false)+Number(p!==cur)<=40))continue
        path.push([types.indexOf(p),f.r,f.x,y])
        if(search(...b,p===cur?r:cur,t+1,d+Number(y===-1)))return true
        path.pop()
        if(report.nodes>50000)return
      }
    }
  }
  search(A,G,R,0,0)
  return report
}
for(const line of readFileSync(0,'utf8').trim().split('\n'))console.log(JSON.stringify(attempt(JSON.parse(line))))

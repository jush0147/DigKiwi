// Exploratory, no new play. Can insisting on the current target remove
// every way to take the very next hole on Wide's earliest possible clock?
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {lock} from '../exit_control/paths.mjs'
import {normalize} from '../exit_map/price.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
function solve(o,d0,L,D,mode){
  const cap=o.rows.slice(o.garbage_rows)
  while(cap.at(-1)===0)cap.pop()
  const holes=o.rows.slice(0,o.garbage_rows).reverse().map(x=>Math.log2(x^1023))
  const q=[o.current,...o.next],prefix=normalize(o,d0)
  const moves=[]
  function dfs(a,g,t,d,h){
    if(d===D+1){
      if(mode!=='loose')for(const s of moves){
        if(s.ok===undefined){
          const {a,g,p,f,y,c}=s
          s.ok=spawn(a,g,p,c)&&spawn(a,g,p,f.p)&&
              (open(a,g,f,y)||distance(a,g,p,f,y,false)+Number(c!==f.p)<=40)
        }
        if(!s.ok)return null
      }
      return moves.map(s=>s.action)
    }
    // The next hole must be reached by L+2. A rescue additionally
    // requires D by L. A Wide start already lost the first milestone.
    const spare=L+2-t-(D+1-d)
    if(spare<0||mode!=='wide'&&d<D&&t-d>L-D)return null
    const allow=spare>0&&(mode==='wide'||d>=D||t-d<L-D)
    const p=holes[d],cur=q[t]
    for(const use of cur===h?[cur]:[cur,h]){
      for(let y=-1;y<=(allow?a.length:-1);y++){
        for(const f of y<0?digs[use][p]:forms[use]){
          const action=[types.indexOf(use),f.r,f.x,y]
          if(!t&&mode!=='loose'&&(action.join('/')===prefix)!==(mode==='wide'))continue
          const b=lock(a,g,p,f,y,o.remaining-d)
          if(!b)continue
          moves.push({a,g,p,f,y,c:cur,action})
          const sol=dfs(b[0],b[1],t+1,d+Number(y===-1),use===cur?h:cur)
          moves.pop()
          if(sol)return sol
        }
      }
    }
    return null
  }
  const path=dfs(cap,o.garbage_rows,0,0,o.hold)
  if(!path||mode==='loose')return Boolean(path)
  const {steps}=replay(o,'',path,false)
  assert(steps&&steps.every(s=>s.keys.length<=40))
  return {path,keys:steps.map(v=>v.keys)}
}
const read=k=>gunzipSync(readFileSync('blind/'+k+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const wide=read('wide')
for(const [i,data]of read('measure').entries())for(const b of data.jobs)if(b.at){
  const {t,L,D}=b.calls.at(-1)
  const {observation:o,decision:d}=wide[i][t]
  if(L>4||D+1>o.garbage_rows||d.action!=='play')continue
  const w=solve(o,d,L,D,'wide'),r=solve(o,d,L,D,'rescue')
  const loose=r?true:solve(o,d,L,D,'loose')
  const end=wide[i][t+L+2]?.observation?.remaining??(100-wide[i].at(-1).cleared)
  const actual=o.remaining-end>=D+1
  assert(!actual||w)
  console.log(JSON.stringify({i,t,L,D,w,r,loose,actual}))
}

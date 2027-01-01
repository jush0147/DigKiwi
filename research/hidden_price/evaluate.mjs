// Inputs to valuation and to both plans are strictly public. The alternative
// timing of R is evaluated independently, with no access to the real R.
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {performance} from 'node:perf_hooks'
import {enumerate} from './routes.mjs'
import {backup} from './backup.mjs'
import {compile} from './buttons.mjs'
const points=ps=>ps.map(p=>[p.e,p.l])
export function eligible(o){
  return o.hold&&o.garbage_rows>=3&&o.garbage_rows<=5&&o.remaining>=10&&o.locked+o.garbage_rows+3<=240
}
export function ask(o,play,prune=true){
  const start=performance.now()
  const z=enumerate(o,play,prune)
  const {frontier,head}=backup(z,play)
  const out={t:o.locked,g:o.garbage_rows,unit:z.unit,pairs:points(frontier),
    moves:[...head].map(([k,c])=>[k,c.seen,points(c.points)]),stats:z.stats}
  for(const [,seen,p]of out.moves)if(seen)assert.equal(p.length,1)
  if(play&&frontier.length>1){
    out.policies=[frontier[0],frontier.at(-1)].map(v=>compile(o,z,v))
  }
  out.ms=performance.now()-start
  const forced=backup(z,false,true)
  out.earlyR=[...forced.head].map(([k,c])=>{
    assert.equal(c.points.length,1)
    return [k,c.points[0].e,c.points[0].l]
  })
  return out
}
export function evaluate(tr){
  const rows=[]
  let play=true
  for(const {observation:o,decision:d}of tr){
    if(!eligible(o)||d.action!=='play')continue
    const row=ask(o,play)
    if(row.policies)play=false
    rows.push(row)
  }
  return rows
}
if(import.meta.filename===process.argv[1]){
  const tr=readFileSync(0,'utf8').trim().split('\n').map(JSON.parse)
  tr.pop()
  console.log(JSON.stringify(evaluate(tr)))
}

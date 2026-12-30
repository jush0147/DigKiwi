// The two sides of a blocked column cannot share material cheaply.
import {lines} from '../separate/archive.mjs'
import {matrix,mass} from '../exit_control/paths.mjs'
import {moves,legal,key} from '../return_path/paths.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const t=23
const game=lines('../return_path/blind/50.jsonl.gz')
const o=game[t].observation,z=matrix(o),s={...z,t:0,d:0}
const pairs=[]
for(const a of moves(z,s))for(const b of moves(z,a))if(b.d&&mass(b.a)<=mass(z.a)){
  pairs.push({a,b,ok:legal(z,s,a)&&legal(z,a,b)})
}
assert.equal(pairs.length,1)
const [{a,b,ok}]=pairs
assert(ok&&b.d===1&&z.H[1]===2)
assert.deepEqual(b.a,[391,4,4])
const known=z.q.slice(2).join('')
assert.equal(known,'TJTZ')
assert.equal(b.r,'S')
const list=[]
for(const p of types)for(const f of forms[p])for(let y=0;y<3;y++){
  const cells=f.rows.flatMap((r,i)=>Array.from({length:10},(_,x)=>x).filter(x=>r>>x&1).map(x=>[i+y,x]))
  list.push({p,r:f.r,x:f.x,y,cells})
}
// Overapproximation. Three surviving original rows are a bottom prefix.
// If a row clears, later placements can span the deleted row's former gap.
// Allow all heights and no support, but retain at most one excess cell
// outside the original rows. It cannot disappear while any original row
// remains: there are too few cells to fill a new row.
function solve(supply,order){
  if(!supply.includes('O'))return {visited:0,answer:null}
  let visited=0
  const memo=new Set()
  function visit(rows,r,t,extra,rest){
    if(!rows.length)return []
    if(t===6)return
    const tag=[t,rest,r,extra,...rows].join('/')
    if(memo.has(tag))return
    memo.add(tag)
    visited++
    const available=order?[supply[t],r]:rest
    for(const {p,r:rot,x,y,cells}of list){
      if(!available.includes(p))continue
      if(cells.some(([_,x])=>x<2)&&p!=='O')continue
      if(p==='O'&&x!==0)continue
      const spill=cells.filter(([i])=>i>=rows.length).length
      if(extra+spill>1||cells.some(([i,j])=>rows[i]>>j&1))continue
      const work=rows.slice()
      for(const [i,j]of cells)if(i<work.length)work[i]|=1<<j
      const done=visit(work.filter(v=>v!==1023),p===supply[t]?r:supply[t],t+1,extra+spill,rest.replace(p,''))
      if(done)return [[p,rot,x,y],...done]
    }
  }
  const answer=visit(b.a,b.r,0,0,b.r+supply)
  return {visited,answer:answer??null}
}
const data={}
for(const x of z.pool)for(const y of z.pool)if(x!==y){
  const q=known+x+y
  data[x+y]={ordered:solve(q,true),free:solve(q,false)}
}
const gate=replay(o,'',[a.step,b.step],false).steps
const baseline=game.slice(t,t+6).map(row=>row.decision)
const historical=game.slice(t,t+7).map(row=>row.observation)
assert.equal(o.remaining-historical.at(-1).remaining,5)
console.log(JSON.stringify({o,gate,baseline,historical,data},null,2))

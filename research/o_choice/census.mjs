// Save exact first/second landing masks. Upper adds arbitrary gravity.
import {panel,solve,kind,mask,normalize} from './solve.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {types,forms} from '../last_source/solver.mjs'
import {matrix} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'
const lower=readFileSync(process.argv[2],'utf8').trim().split('\n').map(JSON.parse)
const header=Object.values(forms).flat().map(f=>[types.indexOf(f.p),f.r,f.x,f.rows.length,...f.rows].join(' '))
const data=[]
let i=0,total=0,empty=0,short=0,offer=0
for(const {game,t,o} of panel()){
  total++
  if(!o.hold){empty++;continue}
  if(o.garbage_rows<5){short++;continue}
  if((o.current==='O')===(o.hold==='O'))continue
  offer++
  const v=solve(o,{upper:true})
  if(!v)continue
  const u=lower[i++]
  assert.equal(u.game,game)
  assert.equal(u.t,t)
  const {a,g,H,q,r,pool}=matrix(o)
  const loc=Object.keys(u.moves).filter(s=>kind(s)==='O').map(s=>s.split('/').map(Number).slice(2))
  assert(g+Math.max(3,a.length+2)<=20)
  data.push([game,t,Math.min(6,g),...H.slice(0,6),a.length,...a,...[v.X,...o.next].map(p=>types.indexOf(p)),mask(pool),loc.length,...loc.flat()].join(' '))
  console.log(JSON.stringify({game,t,moves:v.moves}))
}
assert.equal(i,lower.length)
writeFileSync(process.argv[3],[...header,...data].join('\n')+'\n')
console.error({total,empty,short,offer,i})

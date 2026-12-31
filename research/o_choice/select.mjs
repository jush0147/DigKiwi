// Preselect every strict first-landing miss in the historical seven-lock set.
import {panel,solve,normalize,kind,pop} from './solve.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const roots=[]
for(const {game,t,o,decision} of panel()){
  if(o.garbage_rows<6)continue
  const v=solve(o)
  if(!v)continue
  const wide=normalize(o,decision)
  const options=Object.keys(v.moves).filter(k=>k!=='pass')
  const n=k=>pop[v.moves[k].six]
  const other=k=>Number(kind(k)!==kind(wide))
  options.sort((a,b)=>n(b)-n(a)||other(a)-other(b)||(a<b?-1:a>b?1:0))
  const first=options[0]
  if(n(first)<=n(wide))continue
  const {steps}=replay(o,'',[first.split('/').map(Number)],false)
  assert(steps.length===1&&steps[0].keys.length<=40)
  roots.push({game,t,o,pool:v.pool,wide,wideKeys:decision.inputs,first,
    W:v.moves[wide].six,F:v.moves[first].six,arms:[{first,keys:[steps[0].keys]}]})
}
assert.equal(roots.length,7)
console.log(JSON.stringify(roots,null,2))

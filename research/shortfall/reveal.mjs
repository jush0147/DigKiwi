// Exactly the two missing source letters for an eight-lock race.
// The first cannot depend on either, the second can depend only on X.
import {roots} from './choices.mjs'
import {matrix,witness} from '../exit_control/paths.mjs'
import {frontier} from './panel.mjs'
import assert from 'node:assert/strict'
import {types} from '../last_source/solver.mjs'
const output=[]
for(const {t,o,pool,arms}of roots){
  const z=matrix(o)
  assert(pool.length>1)
  for(const [i,arm] of arms.entries()){
    const [d,g,r,...a]=arm.end.split('/')
    const b={d:+d,g:+g,r,a:a.map(Number)}
    const paths={}
    for(const x of pool)for(const y of pool)if(x!==y){
      const {scores,proofs}=frontier(z,b,[x,y],6)
      const route=[...arm.steps,...(proofs.filter(Boolean).at(-1)??[])]
      const keys=witness(o,route,x+y)
      paths[x+y]={scores,keys}
    }
    output.push({t,i,first:arm.first,paths})
    console.error(t,i,Object.values(paths).reduce((n,v)=>n+v.scores.at(-1),0))
  }
}
console.log(JSON.stringify(output))

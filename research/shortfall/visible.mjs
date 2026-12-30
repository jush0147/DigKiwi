import {roots} from './choices.mjs'
import {matrix,enumerate,witness} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'

// Earliest time to each further dig. All sources and holes used are
// visible at the root. No claim about how well any maximizing route ends.
function frontier({o},arm){
  const z=matrix(o)
  const [d,g]=arm.end.split('/').map(Number)
  const r=arm.end.split('/')[2],a=arm.end.split('/').slice(3).map(Number)
  const s={...z,r,a,g,q:z.q.slice(2),rem:z.rem-d,H:z.H.slice(d)}
  const rows=[]
  for(let m=1;m<=4;m++){
    let found=false
    for(let k=m;k<=4;k++){
      const v=enumerate(s,m,k,{budget:12000000})
      assert(!v.timeout)
      const y=v.found[0]
      rows.push({m,k,nodes:v.nodes,success:!!y,keys:y?witness(o,[...arm.steps,...y.route]):null})
      if(y){found=true;break}
    }
    if(!found)break
  }
  const digs=[2,3,4,5,6].map(t=>d+Math.max(0,...rows.filter(v=>v.success&&v.k+2<=t).map(v=>v.m)))
  return {digs,rows}
}
const all=roots.map(r=>r.arms.map(a=>frontier(r,a)))
console.log(JSON.stringify(all,null,2))

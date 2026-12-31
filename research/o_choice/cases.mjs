import {solve,panel,normalize} from './solve.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const out=[]
for(const {game,t,o,decision} of panel()){
  if(!((game===3&&t===102)||(game===12&&t===185)||(game===21&&t===64)))continue
  const v=solve(o,{witness:true})
  const routes=[]
  for(const [id,byLetter] of Object.entries(v.proofs)){
    const [d,move,second]=id.split(':')
    if(move==='pass'||d!=='6')continue
    for(const [p,route] of Object.entries(byLetter)){
      const {steps}=replay(o,p,route.map(k=>k.split('/').map(Number)),false)
      assert(steps.every(s=>s.keys.length<=40))
      routes.push({move,second,p,route,steps})
    }
  }
  let shadow
  if(game===12){
    const state={...o,locked:t+1,current:o.next[0],next:[...o.next.slice(1),'O']}
    const route=routes[0].route.slice(1,6).map(k=>k.split('/').map(Number))
    shadow=replay(state,'',route,false).steps
    assert.equal(shadow.length,5)
  }
  out.push({game,t,o,shadow,wide:normalize(o,decision),pool:v.pool,moves:v.moves,routes})
}
console.log(JSON.stringify(out,null,2))

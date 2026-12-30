// At t=114, compare P2 and F2 on every legal two-letter reveal.
// After the second lock there is no garbage refill on either route.
import {query} from '../return_path/query.mjs'
import {plan,predict,spawn,move,afterHold} from '../../deploy/physics.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const {o,pool,arms}=JSON.parse(readFileSync('results/choices.json')).find(x=>x.t===114)
const [first,second]=arms[2].keys
function step(s,act,x){
  const keys=act.inputs??act
  const p=act.inputs?plan(s,act):act.reduce((p,k)=>move(s,p,k),spawn(s.rows,s.current))
  const {piece,hold}=afterHold(s,keys[0]==='Hold')
  assert.equal(piece,p.piece)
  const b=predict(s,p)
  assert(!b.refill)
  return {locked:b.locked,current:s.next[0],next:[...s.next.slice(1),x],hold,remaining:b.remaining,
          garbage_rows:b.garbage_rows,rows:b.expected}
}
const worlds=[]
const replies=query(process.argv[2],[...pool].map(x=>step(o,first,x)))
for(const [j,x]of [...pool].entries())for(const y of pool)if(x!==y){
  const s=step(o,first,x)
  const fixed=step(s,second,y),free=step(s,replies[j],y)
  assert(fixed.remaining===o.remaining-1&&free.remaining===o.remaining)
  worlds.push({xy:x+y,fixed,free,reply:replies[j].inputs})
}
const third=query(process.argv[2],worlds.flatMap(w=>[w.fixed,w.free]))
for(const [i,w]of worlds.entries()){
  const a=third[2*i],b=third[2*i+1]
  const end=step(w.fixed,a,null)
  assert.deepEqual(end,step(w.free,b,null))
  w.fixedKeys=[first,second,a.inputs]
  w.freeKeys=[first,w.reply,b.inputs]
  w.end=end
}
assert.equal(worlds.length,20)
console.log(JSON.stringify(worlds))

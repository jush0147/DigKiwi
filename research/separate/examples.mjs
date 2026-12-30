import {flux} from './archive.mjs'
import {matrix,normalize} from '../exit_control/paths.mjs'
import {roots,actions,complete} from './engine.mjs'
import {decode} from '../column_return/decoder.mjs'
import {key,moves,legal} from '../return_path/paths.mjs'
import {types} from '../last_source/solver.mjs'
import {spawn,cells,plan,predict} from '../../deploy/physics.mjs'
import {pair} from './separate.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'

// Check every probe via direct input from standard spawn on the first
// successor. The third spawn can be tested separately.
function testPair(x,a) {
  const o={...x.o,current:x.z.q[1],rows:[...x.o.rows.slice(0,a.g),...a.a,...Array(20-a.g-a.a.length).fill(0)],
           garbage_rows:a.g,hold:a.r,remaining:x.z.rem-a.d,locked:x.t+1,next:[...x.z.q.slice(2),x.z.pool[0]]}
  const choices=pair(x.z,a)
  assert(choices)
  for(const {f,y}of choices){
    const {p:piece,r:rotation,x:column}=f
    const inputs=rotation?['CW']:[]
    const dx=column-Math.min(...cells({...spawn(o.rows,piece),r:rotation}).map(v=>v[1]))
    inputs.push(...Array(Math.abs(dx)).fill(dx<0?'Left':'Right'),'HD')
    const landing=plan(o,{action:'play',inputs,piece,rotation,column,row:o.garbage_rows+y})
    const b=predict(o,landing)
    assert.equal(b.digs,0)
    assert.equal(b.garbage_rows,9)
    const rows=o.rows.slice(o.garbage_rows, o.garbage_rows+11)
    for(let i=0;i<f.rows.length;i++)rows[i+y]|=f.rows[i]
    assert.deepEqual(b.expected.slice(9),rows)
  }
}
const aliases=[]
let tested=0
for(const x of roots()){
  const {first,locks}=actions(x)
  for(const a of first){testPair(x,a);tested+=2}
  if(locks===first.length)continue
  const groups=new Map()
  for(const a of moves(x.z,x.root))if(legal(x.z,x.root,a)){
    const k=key(a)
    if(!groups.has(k))groups.set(k,[])
    groups.get(k).push(a.step)
  }
  for(const [end,paths] of groups)if(paths.length>1){
    assert.equal(paths.length,2)
    aliases.push({i:x.i,t:x.t,o:x.o,end,paths:paths.map(step=>replay(x.o,'',[step],false).steps)})
  }
}
assert.equal(aliases.length,4)
const o={locked:17,remaining:89,garbage_rows:9,current:'T',hold:'J',next:[...'ISOLZ'],
         rows:[...Array.from({length:9},(_,j)=>1023^(1<<j)),1007,967,1007,1,16,...Array(6).fill(0)]}
const paths=[0,1].map(y=>replay(o,'',[[types.indexOf('T'),y?0:2,3,y]],false).steps)
assert.deepEqual(paths[0][0].cap,paths[1][0].cap)
const x=[...roots(48,49)].find(x=>x.t===138)
assert.equal(x.z.pool,'IO')
const {first}=actions(x)
const {ends}=complete(x,first)
const triangle=[]
for(const [k,{d,via}]of ends){
  if(!d||via.length<2)continue
  const [,g,r,...a]=k.split('/')
  const decoded=decode(x.z,{d,g:Number(g),r,a:a.map(Number)})
  const paths=decoded.paths.map(v=>replay(x.o,'',v.split(' ').map(q=>q.split('/').map(Number)),false).steps)
  triangle.push({end:k,via,paths})
}
assert.deepEqual(triangle.map(q=>q.via),[[0,7],[0,35],[7,35]])
assert.equal([...ends.values()].filter(e=>e.d&&e.via.includes(7)).length,2)
const controls=[]
for(const t of [88,100,114,133]){
  const o=flux[t].observation
  const route=flux.slice(t,t+6).map(({observation,decision})=>normalize(observation,decision).split('/').map(Number))
  const {steps}=replay(o,'',route,false)
  let hold=o.hold
  const z=matrix(o)
  const expected=steps.map((step,j)=>{
    if(step.keys[0]==='Hold')hold=z.q[j]
    const target=matrix(flux[t+j+1].observation)
    assert.equal(hold,target.r)
    assert.deepEqual(step.cap,target.a)
    return key({...target,d:z.rem-target.rem})
  })
  controls.push({t,o,steps,expected})
}
console.log(JSON.stringify({tested,controls,aliases,synthetic:{o,paths},joint:{o:x.o,triangle}},null,2))

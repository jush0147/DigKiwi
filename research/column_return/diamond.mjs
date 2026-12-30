// A controlled legal sequence from an empty cap. No seed prediction.
// The initial nine garbage holes are visible. Every later fill uses only
// the public observation, and later bag/garbage values are verifier data.
import {readFileSync} from 'node:fs'
import {spawn,move,predict,cells,afterHold} from '../../deploy/physics.mjs'
import {replay} from '../attainable/motion.mjs'
import {types} from '../last_source/solver.mjs'
import {matrix} from '../exit_control/paths.mjs'
import {decode} from './decoder.mjs'
import assert from 'node:assert/strict'
const rows=h=>h.map(x=>1023^(1<<x)).reverse()
const step=(o,keys,src,h)=>{
  const a=afterHold(o,keys[0]==='Hold')
  const v=keys.reduce((z,k)=>move(o,z,k),spawn(o.rows,o.current))
  assert.equal(a.piece,v.piece)
  const b=predict(o,v)
  const d=100-b.remaining
  const m=rows(h.slice(d,d+b.garbage_rows))
  for(let i=0;i<m.length;i++){
    if(b.expected[i]===null)b.expected[i]=m[i]
    assert.equal(b.expected[i],m[i])
  }
  const t=b.locked+Number(a.hold!==null)
  const next={locked:b.locked,hold:a.hold,current:src[t],next:[...src.slice(t+1,t+6)],
              rows:b.expected,remaining:b.remaining,garbage_rows:b.garbage_rows}
  return {next,k:{piece:v.piece,keys,cells:cells(v),digs:b.digs,cap:next.rows.slice(next.garbage_rows).filter(Boolean)}}
}
const first='TOSZIJL',second='TISZLJO',src=first+second
for(const bag of [first,second])assert.equal(new Set(bag).size,7)
const holes=[8,6,3,2,1,4,5,6,7,8,9,0]
const o={current:'T',hold:null,locked:0,next:[...first.slice(1,6)],garbage_rows:9,remaining:100,
         rows:rows(holes.slice(0,9)).concat(Array(11).fill(0))}
const actions=[
  ['Right','Right','Right','Right','Rot180','HD'],
  ['Hold','Right','CW','HD'],
  ['CCW','HD'],
  ['Right','Right','Right','HD']
]
let root=o
const prefix=[]
for(const keys of actions){
  const a=step(root,keys,src,holes)
  prefix.push(a.k)
  root=a.next
}
assert.deepEqual(matrix(root).a,[1016,1008])
const cases=[]
for(const [inv,x,y,pairs,cap]of JSON.parse(readFileSync(new URL('results/double.json',import.meta.url))).feasible){
  const sequence=first.slice(0,5)+pairs[0].map(v=>v[0]).join('')+second
  const h=[Math.log2(x),Math.log2(y)]
  while(h.length<9)h.push((h.at(-1)+1)%10)
  const state=x===4&&y===2?root:{...root,current:sequence[5],next:[...sequence.slice(6,11)],
                                      rows:rows(h).concat(cap,Array(5).fill(0))}
  assert.deepEqual(matrix(state).H.slice(0,2),h.slice(0,2))
  const paths=pairs.map(pair=>{
    const route=pair.map(([p,r,c])=>[types.indexOf(p),r,c,-1])
    const {steps}=replay(state,second.slice(4),route,false)
    let u=state
    for(const s of steps){
      const a=step(u,s.keys,sequence,state===root?holes:[null,null,null,...h])
      assert.deepEqual(a.k,s)
      u=a.next
    }
    return {route,steps,end:u}
  })
  assert.deepEqual(paths[0].end,paths[1].end)
  const u=paths[0].end
  const target={a:matrix(u).a,g:u.garbage_rows,d:2,r:u.hold}
  const got=decode(matrix(state),target)
  assert.equal(got.paths.length,2)
  cases.push({state,paths})
}
assert.equal(cases.length,14)
assert.deepEqual(cases[0].state,root)
console.log(JSON.stringify({first,second,holes,o,prefix,root,cases}))

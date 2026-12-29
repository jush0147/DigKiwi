// Fixed synthetic continuation proving that the three-lock exclusion
// is tight. Public from the first lock when needed, no host future used.
import {readFileSync,writeFileSync} from 'node:fs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
import {types} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'
const dir=process.argv[2]
const {raw,paths}=JSON.parse(readFileSync(dir+'/tail71.json'))
const z=paths.find(p=>p.id==='LT96'&&p.moves[1]==='3/1/1/1')
const moves=z.moves.concat(['1/0/8/2','3/0/3/3','5/0/5/5','0/1/0/-1'])
const letters='LTOSJ'+types,holes='9601010101010101'
let o=structuredClone(raw)
const steps=[]
for(const [t,k]of moves.entries()){
  const m=k.split('/').map(Number)
  const [p,rotation,column,y]=m
  const inputs=replay(o,'',[m],false).steps[0].keys
  assert(inputs.length<=40)
  const shown=raw.remaining-o.remaining+o.garbage_rows-5
  const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+y,inputs})
  const v=predict(o,landing),after=afterHold(o,inputs[0]==='Hold')
  steps.push({o,k,inputs,digs:v.digs})
  const rows=v.expected.slice()
  for(let i=0;i<v.refill;i++)rows[v.refill-i-1]=1023^(1<<Number(holes[shown+i]))
  o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:after.hold,
     current:after.queue[0],next:[...after.queue.slice(1),letters[t]]}
}
assert.deepEqual(steps.slice(8).map(v=>v.digs),[0,0,0,1])
assert.deepEqual(steps[8].o.rows.slice(3).filter(Boolean),z.a)
assert.equal(raw.remaining-o.remaining,8)
writeFileSync(dir+'/sharp.json',JSON.stringify({letters,holes,steps},null,1)+'\n')

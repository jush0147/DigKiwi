// Post hoc diagnostic. Re-root after the fixed T-piece dig at 8.
// Only the newly public letter varies. There is still no new hole.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {prepare} from '../physical_sharing/reverse.mjs'
import {compile} from '../reveal_frontier/compile.mjs'
import {evaluate} from './value.mjs'
import {observation} from '../exit_map/price.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
const dir=process.argv[2]
const read=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const panel=gunzipSync(readFileSync(new URL('./blind/52.jsonl.gz',import.meta.url))).toString().trim().split('\n').map(JSON.parse)
const {observation:start,decision}=panel[15],o=observation(start)
assert.equal(o.last,'OTSZJL')
const v=predict(start,plan(start,decision)),after=afterHold(start,true)
assert.equal(v.refill,0)
assert.equal(v.digs,1)
assert.equal(v.garbage_rows,3)
const rows=[]
prepare()
for(const x of o.last){
  const raw={rows:v.expected,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:after.hold,
    current:after.queue[0],next:[...after.queue.slice(1),x]}
  if(x==='Z')assert.deepEqual(raw,panel[16].observation)
  const child=observation(raw)
  assert.equal(child.last,o.last.replace(x,''))
  const {unit,output}=evaluate(child,compile(child))
  assert.equal(unit,3645)
  const best=field=>Math.max(...Object.values(output).map(z=>z[field]))
  const prior=best('prior'),free=best('free')
  const top=field=>Object.keys(output).filter(k=>output[k][field]===best(field))
  const keep=Math.max(...top('prior').map(k=>output[k].keep))
  rows.push({x,child,prior,keep,free,optimal:top('free'),short:top('prior'),output})
}
const keys=[...new Set(rows.flatMap(r=>Object.keys(r.output)))]
const fixed=Object.fromEntries(keys.map(k=>[k,rows.reduce((v,r)=>v+(r.output[k]?.free||0),0)]))
const total=Object.fromEntries(['prior','keep','free'].map(f=>[f,rows.reduce((v,r)=>v+r[f],0)]))
const parent=read('values').find(z=>z.i===52&&z.t===15)
assert.equal(parent.unit,6*3645)
assert.deepEqual(total,parent.output['2/1/8/-1'])
console.log(rows.map(({x,prior,keep,free,optimal})=>[x,prior,keep,free,optimal]),total,fixed)
writeFileSync(dir+'/case52.json',JSON.stringify({o,rows,total,fixed},null,1)+'\n')

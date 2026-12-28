import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {compile} from '../reveal_frontier/compile.mjs'
import {select} from './fast.mjs'
import {reduce} from '../reveal_frontier/loss.mjs'
import assert from 'node:assert/strict'
const dir=process.argv[2]
const data=gunzipSync(readFileSync(dir+'/queries.gz')).toString().trim().split('\n').map(JSON.parse)
const old=JSON.parse(readFileSync(process.argv[3]))
let num=0,total=0,d=0,time=0,pre=0
function digest(x){
  return x.constraints.map(a=>a.arms.join('/')).sort()
}
for(const z of data){
 if(Object.keys(z.menu).length<2)continue
 const rep=compile(z.o),{output}=reduce(rep)
 for(const m of ['S','both']){
  if(m==='S'&&Object.values(z.menu).filter(v=>v.upper).length<2)continue
  const a=performance.now()
  const r=select(rep,output,m)
  const dt=performance.now()-a
  time+=dt
  const reference=old[num++]
  total+=reference.dt
  assert.deepEqual(digest(reference),digest(r))
  assert.equal(reference.menu.length,r.menu.length)
  if(r.route==='diagram')d++
  if(dt>60)console.log(z.i,z.t,m,r.keys.length,r.menu.length,dt)
 }
}
console.log(num,d,time,total)

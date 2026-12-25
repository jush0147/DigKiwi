import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
const obs=JSON.parse(readFileSync(0,'utf8'))
const seen=new Map()
for(const line of gunzipSync(readFileSync(process.argv[2])).toString().trim().split('\n')){
  if(!line)continue
  const [i,t,w,...path]=line.split(' '),k=i+','+t
  const {steps,a,b}=replay(obs[k],w,path.map(m=>m.split(',').map(Number)),false)
  assert(a&&b&&steps.length<=10)
  const prefix=steps.slice(0,3).map(s=>s.keys)
  if(seen.has(k))assert.deepEqual(seen.get(k),prefix)
  else seen.set(k,prefix)
  console.log(JSON.stringify([k,w,steps]))
}

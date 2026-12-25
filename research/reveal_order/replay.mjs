// All positive word-prefix pairs are verified under the actual current and
// held pieces. First three placements must encode the same taps for every word.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const obs=JSON.parse(readFileSync(0))
const lines=gunzipSync(readFileSync(process.argv[2])).toString().trim().split('\n')
let o,words,name,starts
for(const line of lines){
  if(line.startsWith('@')){
    const [,i,t]=line.split(' ')
    name=i+','+t
    ;({o,words}=obs[name])
    starts=new Map()
    continue
  }
  if(!line.startsWith('!'))continue
  const [,bits,...route]=line.split(' ')
  const moves=route.map(s=>s.split(',').map(Number))
  for(const [j,w] of words.entries()){
    if(!((Number(bits)>>j)&1))continue
    const {a,b,steps}=replay(o,w,moves,false)
    assert(a&&b&&steps.length<=10)
    for(let i=0;i<3;i++){
      const k=route.slice(0,i+1).join(' ')
      if(starts.has(k))assert.deepEqual(steps[i].keys,starts.get(k))
      else starts.set(k,steps[i].keys)
    }
    console.log(JSON.stringify([name,w,steps]))
  }
}

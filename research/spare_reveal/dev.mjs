import {samples} from '../exit_fibers/source.mjs'
import {evaluate} from './evaluate.mjs'
import {gunzipSync} from 'node:zlib'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const root='../cover_stop/blind'
for(let i=0;i<128;i++){
  const tape=JSON.parse(gunzipSync(readFileSync(root+'/'+String(i).padStart(2,'0')+'.json.gz')))
  for(const o of samples(i,root)){
    const r=evaluate(o),z=tape.shift().joint
    assert(r.unit===z.unit&&r.t===z.t)
    assert.deepEqual(r.head.map(([k,v])=>[k,v[0],v[6],v[8]]),z.head.map(([k,v])=>[k,v[0],v[2],v.at(-1)]))
    console.log(JSON.stringify({i,...r}))
  }
  assert(!tape.length)
}

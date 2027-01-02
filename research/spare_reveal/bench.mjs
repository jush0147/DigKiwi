import {samples} from '../exit_fibers/source.mjs'
import {evaluate} from './evaluate.mjs'
import {evaluate as previous} from '../cover_stop/solve.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {gunzipSync} from 'node:zlib'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
prepare()
let j=0
console.log('i,t,joint,reference')
for(let i=0;i<128;i++){
  const tape=JSON.parse(gunzipSync(readFileSync('blind/'+String(i).padStart(2,'0')+'.json.gz')))
  for(const o of samples(i)){
    const swap=j++%2
    const a=performance.now(),first=swap?previous(o):evaluate(o)
    const b=performance.now(),second=swap?evaluate(o):previous(o)
    const c=performance.now()
    const [r,z]=swap?[second,first]:[first,second]
    assert.deepEqual(r,tape.shift())
    assert.equal(z.unit,r.unit)
    assert.deepEqual(r.head.map(([k,v])=>[k,v[0],v[6],v[8]]),z.head.map(([k,v])=>[k,v[0],v[2],v.at(-1)]))
    console.log([i,o.locked,swap?c-b:b-a,swap?b-a:c-b].join(','))
  }
  assert(!tape.length)
}

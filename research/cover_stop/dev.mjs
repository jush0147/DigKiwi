// #439 development only.
import {evaluate} from './solve.mjs'
import {samples} from '../exit_fibers/source.mjs'
import {gunzipSync} from 'node:zlib'
import {readFileSync} from 'node:fs'
import {prepare} from '../physical_sharing/reverse.mjs'
import assert from 'node:assert/strict'
prepare()
for(let i=0;i<192;i++){
  const file='../exit_fibers/blind/'+String(i).padStart(2,'0')+'.json.gz'
  const known=JSON.parse(gunzipSync(readFileSync(file)))
  for(const o of samples(i,'../exit_fibers/blind')){
    const z=known.shift(),t=o.locked
    const by={}
    for(const mode of ['eager','exact','choose']){
      const t0=performance.now(),v=evaluate(o,mode)
      by[mode]={...v,ms:performance.now()-t0}
      assert.equal(v.unit,z.unit)
      const left=Object.fromEntries(z.head.map(([k,h])=>[k,h.full]))
      if(mode!=='choose')assert.deepEqual(Object.fromEntries(v.head.map(([k,a])=>[k,a[2]])),left,[i,t,mode].join('/'))
      else{
        assert.equal(left[v.move]||0,z.full)
        for(const [k,a]of [...v.head,...v.refined])assert(a[2]<=(left[k]||0)&&(left[k]||0)<=a[3])
      }
    }
    assert.deepEqual(by.eager.head,by.exact.head)
    console.log(JSON.stringify({i,t,ms:z.geo,...by}))
  }
  assert.equal(known.length,0)
}

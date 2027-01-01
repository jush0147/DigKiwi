// Run once across all registered tapes. No reference computation inside clocks.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {prepare} from '../physical_sharing/reverse.mjs'
import {samples} from '../exit_fibers/source.mjs'
import {evaluate} from './solve.mjs'
import {tree,score} from '../exit_fibers/menu.mjs'
import {enumerate} from '../exit_fibers/worlds.mjs'
const source=process.argv[2]||'blind'
const N=JSON.parse(readFileSync(source+'/draw.json')).seeds.length
const modes=['plain','fast','choose']
const times=[]
let order=0
prepare()
for(let i=0;i<N;i++){
  const blind=source==='blind'
  const data=blind?JSON.parse(gunzipSync(readFileSync('blind/'+String(i).padStart(2,'0')+'.json.gz'))):null
  for(const o of samples(i,source)){
    const row={i,t:o.locked},vals={}
    for(let j=0;j<3;j++){
      const k=modes[(order+j)%3],mode=k==='plain'?'eagerFlat':k
      const a=performance.now()
      const v=evaluate(o,mode)
      row[k]=performance.now()-a
      vals[k]=v
    }
    order++
    const a=performance.now()
    const raw=enumerate(o)
    row.reference=performance.now()-a
    const old=score(tree(raw.items))
    assert.deepEqual(vals.plain.head,vals.fast.head)
    const ref=Object.fromEntries(old.head.map(([k,v])=>[k,v.full]))
    assert.deepEqual(Object.fromEntries(vals.fast.head.map(([k,v])=>[k,v[2]])),ref)
    assert.equal(ref[vals.choose.move]||0,old.values.full)
    if(blind){
      const z=data.shift()
      assert.deepEqual(vals.choose,z.choice)
      assert.deepEqual(vals.fast.head,z.joint.head.map(([k,v])=>[k,v.slice(0,4)]))
    }
    times.push({...row,eager:vals.plain.stats,optimized:vals.fast.stats})
  }
  if(blind)assert.equal(data.length,0)
}
console.log(JSON.stringify(times))

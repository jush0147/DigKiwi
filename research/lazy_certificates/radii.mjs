// Exploratory after freeze. Maximize the price spread a single public
// policy can withstand. Expand only the rival supports actually needed.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {prepare} from '../physical_sharing/reverse.mjs'
import {build,either} from './policies.mjs'
import {adjustable} from './range.mjs'
import {right} from './right.mjs'
import {fixed,cmp} from './fixed.mjs'
prepare()
const [src,dest=src]=process.argv.slice(2)
const rows=gunzipSync(readFileSync(src+'/values.gz')).toString().trim().split('\n').map(JSON.parse)
const out=[]
for(const {i,t,o,test:z}of rows)if(z){
  const arms=build(o),a=arms[z.first],b=either(Object.keys(arms).filter(k=>k!==z.first).map(k=>arms[k]))
  try{
    const check=right(a,b)
    let r
    try{
      r=fixed(a,b)
      assert.deepEqual(r.radius,check.radius)
    }catch(e){
      if(e.message!=='frontier budget')throw e
      r={radius:check.radius,initial:e.message}
    }
    const adaptive=adjustable(a,arms,z)
    assert(cmp(r.radius,adaptive.flex)<=0)
    assert.equal(r.radius[1]===0,z.fixedAll)
    if(z.fixed<=0)assert(cmp(r.radius,[2,1])>=0)
    if(z.flex>0)assert(cmp(r.radius,[2,1])<0)
    if(r.steps>=4||r.peak>200||z.universal&&!z.fixedAll)console.log(i,t,r)
    out.push({i,t,...r,check,adaptive})
  }catch(e){
    if(!e.message.endsWith(' budget'))throw e
    console.log('incomplete',i,t,e.message)
    out.push({i,t,error:e.message})
  }
}
writeFileSync(dest+'/radii.json',JSON.stringify(out,null,1)+'\n')

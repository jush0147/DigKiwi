import {evaluate} from './value.mjs'
import {compile} from '../reveal_frontier/compile.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
const [source,dir]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(source+'/'+f)).toString().trim().split('\n').map(JSON.parse)
const menus=read('menus.gz')
const data=read('queries.gz')
const out=[]
for(const {i,t,both,S}of menus){
 if(S.keys.length<2)continue
 const z=data.find(v=>v.i===i&&v.t===t)
 const rep=compile(z.o)
 const start=performance.now(),v=evaluate(z.o,rep),ms=performance.now()-start
 assert.deepEqual(S.keys,Object.keys(v.output))
 for(const k of S.keys)assert.equal(v.output[k].prior*z.unit,z.menu[k].legal[2]*v.unit)
 const best=Math.max(...S.keys.map(k=>v.output[k].free))
 const optimal=S.keys.filter(k=>v.output[k].free===best)
 const short=Math.max(...S.keys.map(k=>v.output[k].prior))
 const flip=optimal.every(k=>v.output[k].prior<short)
 const lost=!both.menu.some(j=>optimal.includes(both.keys[j]))
 if(lost||flip||ms>600)console.log(i,t,z.o.g,v.unit,ms.toFixed(1),flip,lost,best)
 out.push({i,t,ms,...v})
}
writeFileSync(dir+'/old.json',JSON.stringify(out)+'\n')

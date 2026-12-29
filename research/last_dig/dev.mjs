import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {prepare} from '../physical_sharing/reverse.mjs'
import {compile} from './cut.mjs'
import {evaluate} from './price.mjs'
const [dir,only]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const data=read('queries'),values=read('values')
prepare()
let sum=0
for(const {i,t,output,unit} of values){
  if(only&&i!=only)continue
  const {o}=data.find(v=>v.i===i&&v.t===t)
  const start=performance.now()
  const tree=compile(o),part=performance.now()
  const v=evaluate(o,tree),ms=performance.now()-start
  assert.deepEqual(v.output,output,[i,t].join(':'))
  assert.equal(v.unit,unit)
  sum+=ms
  if(ms>60||only)console.log(i,t,ms.toFixed(2),(part-start).toFixed(2),JSON.stringify(v.stats),Math.round(process.memoryUsage().rss/1e6))
}
console.log(sum)

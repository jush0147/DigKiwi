import {prepare} from '../physical_sharing/reverse.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {choose} from './choose.mjs'
import assert from 'node:assert/strict'
const src='../last_dig/blind/'
const a=gunzipSync(readFileSync(src+'values.gz')).toString().trim().split('\n').map(JSON.parse)
const ref=JSON.parse(readFileSync(src+'rounded.json')).rows
prepare()
const stats={}
for(const [j,{i,t,o}]of a.entries()){
 const v=ref.find(r=>r.i===i&&r.t===t)
 const m=Object.fromEntries(Object.entries(v?.moves||{}).filter(([,a])=>a[8]).map(([k,a])=>[k,a[8]]))
 const n=Object.keys(m).length
 const b=stats[Math.min(2,n)]??=[0,0,0,0,0,0,0]
 b[0]++
 for(const l of j%2?[true,false]:[false,true]){
   const ts=performance.now(),out=choose(o,l),ms=performance.now()-ts
   const k=l?4:1
   b[k]+=ms;b[k+1]+=out.stats.visits||0;b[k+2]+=out.stats.tests||0
   if(ms>90)console.log(i,t,l,ms.toFixed(2),out.method)
   if(!l)assert.deepEqual(out.costs||{},m,[i,t].join('/'))
   if(n)assert.equal(m[out.move],v.values[8])
   else assert.equal(out.move,null)
 }
}
console.log(stats)

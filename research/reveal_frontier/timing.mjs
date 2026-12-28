import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {compile} from './compile.mjs'
import {reduce} from './loss.mjs'
import {packed} from './packed.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
const [src,dest]=process.argv.slice(2)
const data=gunzipSync(readFileSync(src+'/queries.gz')).toString().trim().split('\n').map(JSON.parse)
const rows=[]
prepare()
let num=0
function run({i,t,o,menu},measure){
  const a=performance.now(),rep=compile(o)
  const build=performance.now()-a
  const times=[0,0]
  const methods=[reduce,packed]
  for(let j=0;j<6;j++){
    const left=(num+j)%2
    for(const k of [left,1-left]){
      const begin=performance.now()
      const answer=methods[k](rep)
      times[k]+=performance.now()-begin
      if(!j){
        const values=k?answer:Object.fromEntries(Object.entries(answer.output).map(([a,x])=>[a,[x.first,x.keep,x.free]]))
        assert.deepEqual(values,Object.fromEntries(Object.entries(menu).map(([a,x])=>[a,x.legal])))
      }
    }
  }
  if(measure)rows.push([i,t,build,times[0]/6,times[1]/6])
  num++
}
for(const z of data.filter(z=>Object.keys(z.menu).length).slice(0,60))run(z,false)
for(const z of data)run(z,true)
const totals=[2,3,4].map(j=>rows.reduce((a,v)=>a+v[j],0))
console.log(totals)
writeFileSync(dest+'/paired.json',JSON.stringify({totals,rows})+'\n')

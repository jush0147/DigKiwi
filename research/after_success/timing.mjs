// Secondary, wall-clock comparison. No adaptation to timing or seeds.
// The implementation deliberately charges both complete bounding passes.
import {readFileSync,writeFileSync} from 'node:fs'
import {explore} from './solve.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import assert from 'node:assert/strict'
const [src,dst]=process.argv.slice(2)
const rows=readFileSync(src+'/cases.jsonl','utf8').trim().split('\n').map(JSON.parse)
prepare()
function run(z,bounds){
  const keys=z.groups.flat()
  if(!bounds){
    const table=explore(z.o,keys).table
    return [false,z.pairs.map(p=>Math.sign(table[p.x].keep-table[p.y].keep))]
  }
  const lo=explore(z.o,keys,{mode:'straight'}).table
  const hi=explore(z.o,keys,{mode:'static'}).table
  const pending=new Set()
  const v=z.pairs.map(({x,y})=>{
    if(lo[x].keep>hi[y].keep)return 1
    if(lo[y].keep>hi[x].keep)return -1
    if(lo[x].keep===hi[x].keep&&lo[y].keep===hi[y].keep)return 0
    pending.add(x);pending.add(y)
    return null
  })
  if(pending.size){
    const exact=explore(z.o,[...pending]).table
    for(const [j,p] of z.pairs.entries())if(v[j]===null)v[j]=Math.sign(exact[p.x].keep-exact[p.y].keep)
  }
  return [!!pending.size,v]
}
for(const z of rows.slice(0,12))for(const b of [true,false])run(z,b)
const output=[]
for(let rep=0;rep<4;rep++)for(const [j,z]of rows.entries()){
  const record={rep,i:z.i,t:z.t}
  for(const bounds of (j+rep)%2?[true,false]:[false,true]){
    const t=performance.now()
    const [fallback,order]=run(z,bounds)
    record[bounds?'two_pass_us':'exact_us']=Math.round((performance.now()-t)*1000)
    if(bounds)record.fallback=fallback
    assert.deepEqual(order,z.pairs.map(p=>Math.sign(p.delta)))
  }
  output.push(record)
}
const totals=Object.fromEntries(['exact_us','two_pass_us','fallback'].map(k=>
  [k,[0,1,2,3].map(rep=>output.filter(v=>v.rep===rep).reduce((s,x)=>s+x[k],0))]))
console.log(totals)
writeFileSync(dst+'/benchmark.json',JSON.stringify({totals,output})+'\n')

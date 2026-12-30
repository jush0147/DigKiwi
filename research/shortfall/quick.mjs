// Standalone microbenchmark. One further dig in the four visible locks.
import {possible} from './prefix.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const pop=Array.from({length:1024},(_,j)=>j.toString(2).split('1').length-1)
const strips=pop.map((_,mask)=>{
  const out=[]
  while(mask){
    const first=mask&-mask,end=(mask+first)&~mask
    const run=end-first
    out.push(run)
    mask^=run
  }
  return out
})
function area({a,h}){
  let n=0
  for(let i=0;a[i]&h;i++)n+=10-pop[a[i]]
  return (n+3)>>2
}
export function bound({a,h}){
  if(!(a[0]&h))return 0
  let mask=0,k=0,cost=0
  while(a[k]&h)mask|=1023^a[k++]
  for(const m of strips[mask]){
    let need=0
    for(let i=0;i<k;i++)need+=pop[m&~a[i]]
    cost+=(need+3)>>2
  }
  return cost
}
export function bench(pairs,file){
  const tests={area:b=>area(b)>3,strip:b=>bound(b)>3,align:b=>!possible(b,b.z,3),
               combined:b=>bound(b)>3||!possible(b,b.z,3)}
  const table=JSON.parse(readFileSync('results/cover.json')).byPrefix
  for(const b of pairs){
    const v=table[b.prefix]
    assert(area(b)===v[1]&&bound(b)===v[2])
  }
  const times={},excluded={}
  for(const [name,test]of Object.entries(tests)){
    times[name]=[]
    excluded[name]=pairs.filter(test).length
  }
  function count(test){
    let n=0
    for(const item of pairs)n+=Number(test(item))
    return n
  }
  const order=Object.keys(tests)
  for(let i=0;i<16;i++){
    for(const name of order){
      const t=performance.now()
      const n=count(tests[name])
      const ms=performance.now()-t
      assert(n===excluded[name])
      if(i>=4)times[name].push(+ms.toFixed(4))
    }
    order.push(order.shift())
  }
  writeFileSync(file,JSON.stringify({n:pairs.length,excluded,ms:times},null,2)+'\n')
}

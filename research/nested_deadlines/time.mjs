// Optional single pass timing after loading the shared five-dig certificates.
// The exact-check command does not compare timings.
import assert from 'node:assert/strict'
import {input} from './context.mjs'
import {reference} from './baseline.mjs'
import {fast,baselineCurve} from './front.mjs'

function measure(f){
  const start=process.threadCpuUsage()
  const value=f()
  const {user,system}=process.threadCpuUsage(start)
  return [value,user+system]
}
console.log('panel,index,first,baseline_us,fast_us')
for(const [p,n] of [['reference',186],['partial',252]]){
  for(let i=0;i<n;i++){
    const item=input(p,i)
    const test={
      baseline:()=>baselineCurve(item,reference(p,i,'keys',item).table).curve,
      fast:()=>fast(item).curve
    }
    const order=i%2?['fast','baseline']:['baseline','fast']
    const row={}
    for(const name of order)row[name]=measure(test[name])
    assert.deepEqual(row.baseline[0],row.fast[0])
    console.log([p,i,order[0],row.baseline[1],row.fast[1]].join(','))
  }
}

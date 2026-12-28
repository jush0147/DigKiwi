import {parentPort,workerData} from 'node:worker_threads'
import {reference} from './baseline.mjs'
import {compare} from './front.mjs'
import {case21,sweep,fifths} from './cases.mjs'
import {input} from './context.mjs'
import {hand} from './independent.mjs'
import {policies} from './policies.mjs'

function trial(item){
  const {panel,i}=item
  const r=reference(panel,i,'keys',item)
  const {stats,...result}=compare(item,r.table)
  const record={...r,...result,quick:stats}
  const witnesses=result.curve.length===1?null:policies(item,record)
  parentPort.postMessage({record,witnesses})
}

const {offset,stride}=workerData
for(const [p,n] of [['reference',186],['partial',252]]){
  for(let i=offset;i<n;i+=stride)trial(input(p,i))
}
if(offset===0){
  const item=case21()
  trial(item)
  parentPort.postMessage({check:hand(item)})
}
let task=0
for(const h of fifths)for(const col of [6,8])
  if(task++%stride===offset)parentPort.postMessage({variant:sweep(h,col)})

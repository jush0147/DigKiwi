import {Worker,isMainThread,parentPort} from 'node:worker_threads'
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {types} from '../last_source/solver.mjs'
import {search} from './search.mjs'
const root=new URL('evidence/',import.meta.url)
const jobs=readFileSync(new URL('jobs.jsonl',root),'utf8').trim().split('\n').map(JSON.parse)
if(!isMainThread){
  parentPort.on('message',i=>{
    const job=jobs[i]
    const expected=Object.fromEntries(Object.entries(job.arms).map(([k,s])=>
      [k,[...s].reduce((m,p)=>m|1<<types.indexOf(p),0)]))
    const v=search(job.obs,{method:'audit',check:true})
    assert.deepEqual(v.arms,expected,JSON.stringify([i,v.arms,expected]))
    assert.deepEqual(v.values,job.values,JSON.stringify([i,v.values,job.values]))
    parentPort.postMessage([i,v.stats])
  })
}else{
  const result=[]
  let n=0,next=0
  await Promise.all(Array.from({length:3},()=>new Promise((resolve,reject)=>{
    const w=new Worker(new URL(import.meta.url))
    function send(){
      if(next<jobs.length)w.postMessage(next++)
      else w.terminate().then(resolve,reject)
    }
    w.on('error',reject)
    w.on('message',([i,v])=>{
      result[i]=[i,v.nodes,v.shapes,v.edges,v.walks,v.ends,v.checked,v.abstract].join(',')
      if(++n%500===0)console.log(n)
      send()
    })
    send()
  })))
  const out='job,nodes,shapes,edges,walks,ends,checked,abstract\n'+result.join('\n')+'\n'
  const plain=out.trim().split('\n').map(x=>x.split(',').slice(0,6).join(',')+'\n').join('')
  assert.equal(plain,readFileSync(new URL('audit.csv',root),'utf8').replaceAll('\r\n','\n'))
  const path=new URL('audit-bounds.csv',root)
  if(process.argv[2]==='--save')writeFileSync(path,out,{flag:'wx'})
  else assert(out===readFileSync(path,'utf8').replaceAll('\r\n','\n'))
  console.log('Verified',result.length,'complete menus and delay curves')
}

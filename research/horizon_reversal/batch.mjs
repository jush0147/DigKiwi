import {Worker} from 'node:worker_threads'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {join} from 'node:path'
import assert from 'node:assert/strict'
import {selected} from './panels.mjs'

const save=process.argv[2]==='--save'?process.argv[3]:null
const dir=save||'research/horizon_reversal/evidence'
if(process.argv.length!==2)assert(save)
if(save)mkdirSync(save)
const start=performance.now(),cost=process.cpuUsage()
const table=new Map()
function run(offset,stride){
  return new Promise((resolve,reject)=>{
    const w=new Worker(new URL('./worker.mjs',import.meta.url),{workerData:{offset,stride}})
    w.on('message',r=>{
      table.set(r.panel+r.i,r)
      console.log(table.size,r.panel,r.i,r.rows.map(l=>Object.values(l.byU).reduce((s,a)=>s+a.top,0)).join('/'))
    })
    w.on('error',reject)
    w.on('exit',code=>code?reject(Error('worker exit '+code)):resolve())
  })
}
await Promise.all(Array.from({length:4},(_,i)=>run(i,4)))
assert.equal(table.size,selected().length)
const content=selected().map(([p,i])=>JSON.stringify(table.get(p+i))+'\n').join('')
const file=join(dir,'panels.jsonl')
if(save)writeFileSync(file,content,{flag:'wx'})
else assert(readFileSync(file,'utf8').replaceAll('\r\n','\n')===content,'panel mismatch')
console.log(save?'Saved':'Verified',table.size,Math.round(performance.now()-start),process.cpuUsage(cost))

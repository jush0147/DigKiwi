import {Worker} from 'node:worker_threads'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {join} from 'node:path'
import assert from 'node:assert/strict'

const dir='research/nested_deadlines/evidence'
const save=process.argv[2]==='--save'?process.argv[3]:null
if(process.argv.length!==2)assert(save,'usage: node reproduce.mjs [--save NEW_DIRECTORY]')
const entries=[],variants=[],threads=4
const cpu=process.cpuUsage(),start=performance.now()
let check
function launch(offset) {
  return new Promise((resolve,reject)=>{
    const w=new Worker(new URL('./batch.mjs',import.meta.url),{workerData:{offset,stride:threads}})
    w.on('message',message=>{
      if(message.check)check=message.check
      else if(message.variant)variants.push(message.variant)
      else entries.push(message)
    })
    w.on('error',reject)
    w.on('exit',code=>code?reject(Error('worker exit '+code)):resolve())
  })
}
await Promise.all(Array.from({length:threads},(_,i)=>launch(i)))
const {report}=await import('./report.mjs')
const outputs=report(entries,variants,check)
if(save)mkdirSync(save)
for(const [file,content]of Object.entries(outputs)){
  if(save)writeFileSync(join(save,file),content,{flag:'wx'})
  else if(readFileSync(join(dir,file),'utf8').replaceAll('\r\n','\n')!==content)
    throw Error('Mismatch in '+file)
}
console.log(outputs['summary.json'])
console.log((save?'Wrote ':'Verified ')+Object.keys(outputs).length+' outputs')
console.log({threads,wall_ms:Math.round(performance.now()-start),cpu_us:process.cpuUsage(cpu)})

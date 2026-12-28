// Node 24 from the repository root. This command only reads the repository.
import {Worker} from 'node:worker_threads'
import {readFileSync} from 'node:fs'
const dir='research/one_more_dig/'
const tasks=[
 ['opening','frontier','',4],['tied','tied','',4],
 ['reference','worker','reference',2],['partial','worker','partial',2],
 ['split','worker','split',1],
 ['refwork','sharing','reference',2],['partwork','sharing','partial',2]
]
const queue=[],logs={}
for(const [key,name,panel,n] of tasks){
  logs[key]=[]
  for(let j=0;j<n;j++)queue.push(()=>new Promise((resolve,reject)=>{
    const argv=[...[panel].filter(Boolean),String(j),String(n)]
    const thread=new Worker(new URL('./'+name+'.mjs',import.meta.url),{argv})
    let received=0
    thread.on('message',item=>{logs[key].push(item);received++})
    thread.once('error',reject)
    thread.once('exit',code=>{
      if(code!==0||!received)reject(Error('Failed or empty '+key+' shard '+j))
      else resolve()
    })
  }))
}
async function runner(){while(queue.length)await queue.shift()()}
await Promise.all(Array.from({length:4},runner))
const {report}=await import('./report.mjs')
const files=report(logs)
for(const [name,str] of Object.entries(files)){
  const old=readFileSync(dir+'evidence/'+name,'utf8').replaceAll('\r\n','\n')
  if(str!==old)throw Error('Difference in '+name)
}
console.log(files['summary.json'])
console.log('Reproduced all '+Object.keys(files).length+' files.')

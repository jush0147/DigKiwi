// Node 24 from the repository root. This command only reads the repository.
import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
import {readFileSync} from 'node:fs'
const dir='research/one_more_dig/'
const run=promisify(execFile)
const tasks=[
 ['opening','frontier','',4],['tied','tied','',4],
 ['reference','worker','reference',2],['partial','worker','partial',2],
 ['split','worker','split',1],
 ['refwork','sharing','reference',2],['partwork','sharing','partial',2]
]
const queue=[],logs={}
for(const [key,name,panel,n] of tasks){
  logs[key]=[]
  for(let j=0;j<n;j++)queue.push(async()=>{
    const args=[dir+name+'.mjs',...[panel].filter(Boolean),String(j),String(n)]
    const {stdout}=await run(process.execPath,args,{maxBuffer:32*1024*1024})
    logs[key].push(...stdout.trim().split('\n').filter(Boolean).map(JSON.parse))
  })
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

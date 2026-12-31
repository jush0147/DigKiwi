import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const o=JSON.parse(gunzipSync(readFileSync('blind/56.jsonl.gz')).toString().split('\n')[33]).observation
const routes={}
let w
for(const row of readFileSync(process.argv[2],'utf8').trim().split('\n')){
  const [op,...fields]=row.split(' ')
  if(op==='B'){w=fields[0];routes[w]=[]}
  if(op==='E')assert(fields[0]===w&&Number(fields[2])===routes[w].length&&fields[3]==='1')
  if(op!=='R')continue
  const path=[]
  for(let j=0;j<fields.length;j+=4)path.push(fields.slice(j,j+4).map(Number))
  const {steps}=replay(o,w,path,false)
  assert(steps&&steps.every(x=>x.keys.length<=40))
  routes[w].push({path,keys:steps.map(s=>s.keys)})
}
// One tight example for the lower bound. This fixed word is only a witness.
const word='ILOIJT'
const path=[[1,0,0,2],[2,1,5,-1],[6,3,6,-1],[5,1,2,-1],[4,1,8,-1],[1,0,2,2],
  [0,1,4,0],[6,0,7,2],[1,0,5,2],[3,1,7,1],[5,1,1,0],[0,1,0,-1]]
routes.tight={word,path,keys:replay(o,word,path,false).steps.map(s=>s.keys)}
console.log(JSON.stringify(routes,null,2))

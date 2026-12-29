import {gunzipSync} from 'node:zlib'
import {readFileSync} from 'node:fs'
import {plan,cells} from '../../deploy/physics.mjs'
const root=process.argv[2]
const n=JSON.parse(readFileSync(root+'/draw.json')).seeds.length
const a=[]
for(let i=0;i<n;i++){
  const path=root+'/'+String(i).padStart(2,'0')+'.jsonl.gz'
  const lines=gunzipSync(readFileSync(path)).toString().trim().split('\n')
  lines.pop()
  a.push(lines.map(r=>{
    const {observation:o,decision:d}=JSON.parse(r)
    return cells(plan(o,d)).map(([y,x])=>[y-o.garbage_rows,x])
  }))
}
console.log(JSON.stringify(a))

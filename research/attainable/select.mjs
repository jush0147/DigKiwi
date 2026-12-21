// Search for one executable suffix per (word, three-move prefix).
// A miss in this restricted input search is not an impossibility proof.
import {replay} from './motion.mjs'
import {readFileSync} from 'node:fs'
const {initial,rows}=JSON.parse(readFileSync(0,'utf8'))
const ok=new Set()
for(const row of rows){
  const [i,t,w,...moves]=row.split(' ')
  const tag=w+" "+moves.slice(0,3).join(' ')
  if(ok.has(tag)) continue
  const result=replay(initial,w,moves.map(s=>s.split(',').map(Number)),false)
  if(result.a&&result.b){ok.add(tag);console.log(row)}
}

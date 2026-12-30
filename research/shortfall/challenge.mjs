// Try to match actual historical digs by six with a qualifying pair,
// even granting free supported placements on and after that pair.
// The upper search regenerates all shapes from guideline coordinates.
import {readFileSync} from 'node:fs'
import {lines} from '../separate/archive.mjs'
import {matrix,mass} from '../exit_control/paths.mjs'
import {key,moves} from '../return_path/paths.mjs'
import {upper} from './relaxed.mjs'
import assert from 'node:assert/strict'
const results=[]
let game,previous
for(const {i,t,dug,best} of JSON.parse(readFileSync('results/panel.json'))){
  if(dug<=best.at(-1))continue
  if(i!==previous){game=lines('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz');previous=i}
  const z=matrix(game[t].observation)
  const pairs=new Set()
  for(const a of moves(z,{...z,t:0,d:0}))for(const b of moves(z,a)){
    if(b.d&&mass(b.a)<=mass(z.a))pairs.add(key(b))
  }
  assert(pairs.size)
  let visited=0,possible=false
  for(const end of pairs){
    const v=upper(z.q,z.H,{end},6,dug)
    visited+=v.visited
    if(v.exceeds){possible=true;break}
  }
  results.push({i,t,dug,n:pairs.size,possible,visited})
  if(results.length%20===0)console.error(results.length)
}
console.log(JSON.stringify(results))

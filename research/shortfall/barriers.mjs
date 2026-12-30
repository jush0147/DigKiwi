// Count compulsory cap prefixes in the old #368 panel. Deduplicate outcomes
// within each observation before aggregating by their required row masks.
import {readFileSync,writeFileSync} from 'node:fs'
import {lines} from '../separate/archive.mjs'
import {key,moves,legal} from '../return_path/paths.mjs'
import {matrix,mass,witness} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'
const csv=readFileSync('../separate/results/windows.csv','utf8').trim().split('\n')
const columns=csv.shift().split(',')
const counts=new Map(),pairs=[]
let previous,game
for(const line of csv){
  const row=line.split(',')
  const [i,t]=row.map(Number)
  if(i!==previous){previous=i;game=lines('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz')}
  const z=matrix(game[t].observation),s={...z,d:0,t:0}
  const target=key({...matrix(game[t+2].observation),d:z.rem-game[t+2].observation.remaining})
  const mark=(b,k)=>{
    const prefix=[]
    for(const r of b.a){
      if(!(r>>z.H[b.d]&1))break
      prefix.push(r)
    }
    const label=prefix.join('/')
    if(!counts.has(label))counts.set(label,[0,0,0])
    counts.get(label)[k]++
    if(k===1&&process.argv[3])pairs.push({a:b.a,r:b.r,t:2,d:b.d,z,h:1<<z.H[b.d],prefix:label})
    if(k!==1){
      const start=t+(k===0?0:2)
      let j=start
      while(game[j].observation.remaining===game[j+1].observation.remaining)j++
      // Minimum observed preparations over all archived examples.
      const v=counts.get(label)
      v[3]=Math.min(j-start,v[3]??Infinity)
    }
  }
  mark(s,0)
  const seen=new Set()
  let hist=false
  for(const a of moves(z,s)){
    if(!legal(z,s,a))continue
    for(const b of moves(z,a)){
      const label=key(b)
      if(label===target&&!hist&&legal(z,a,b)){mark(b,2);hist=true}
      if(!b.d||mass(b.a)>mass(s.a)||seen.has(label)||!legal(z,a,b))continue
      if(b.a.slice(0,3).join('/')==='991/1013/775'&&!(b.a[3]>>z.H[b.d]&1)&&process.argv[2]){
        const o=game[t].observation,steps=[a.step,b.step]
        writeFileSync(process.argv[2],JSON.stringify({i,t,o,steps,keys:witness(o,steps),end:label,h:z.H[b.d]})+'\n')
      }
      seen.add(label)
      mark(b,1)
    }
  }
  assert(hist&&seen.size===+row[columns.indexOf('clean_ends')])
}
console.log(JSON.stringify(Object.fromEntries(counts)))
if(process.argv[3]){const {bench}=await import('./quick.mjs');bench(pairs,process.argv[3])}

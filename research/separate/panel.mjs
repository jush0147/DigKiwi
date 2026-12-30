import {readFileSync,writeFileSync} from 'node:fs'
import {gzipSync} from 'node:zlib'
import {solve} from './rejoin.mjs'
import {lines} from './archive.mjs'
import assert from 'node:assert/strict'
const dir=process.argv[2]
const rows=readFileSync(dir+'/history.csv','utf8').trim().split('\n').slice(1)
const out=[['game','t','mode','dig6','abstract','states','tested','hit','loose','earliest']],witness=[]
let game,prev
for(const line of rows){
  const [i,t,ac,c,,ad,d]=line.split(',').map(Number)
  if(!Number.isInteger(i)||ac===c&&ad===d)continue
  if(prev!==i){
    game=lines('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz')
    prev=i
  }
  const o=game[t].observation,goal=game[t+6].observation
  assert(solve(o,goal,'any',false).ok)
  for(const [mode,on]of [['clean',ac>c],['dig',ad>d]]){
    if(!on)continue
    const exact=solve(o,goal,mode,false)
    const loose=exact.ok||solve(o,goal,mode,true).ok
    let earliest=0
    if(exact.ok){
      earliest=6
      for(let j=2;j<6;j++)if(solve(o,game[t+j].observation,mode,false).ok){earliest=j;break}
      witness.push({i,t,mode,steps:exact.steps})
    }
    out.push([i,t,mode,exact.D,exact.abstract,exact.states,exact.checks,+exact.ok,+loose,earliest])
  }
}
assert.equal(out.length,583)
writeFileSync(dir+'/panel.csv',out.map(r=>r.join(',')+'\n').join(''))
writeFileSync(dir+'/routes.json.gz',gzipSync(JSON.stringify(witness)))
console.log({checks:out.length-1,hits:witness.length})

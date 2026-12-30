// Historical diagnostics only. Enumerate complete two-lock consequences,
// then test the remaining visible locks up to lock six.
import {combined} from './prefix.mjs'
import {lines} from '../separate/archive.mjs'
import {readFileSync} from 'node:fs'
import {moves,legal,key} from '../return_path/paths.mjs'
import {matrix,enumerate,mass,witness} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'

const records=readFileSync(new URL('../separate/results/panel.csv',import.meta.url),'utf8').trim().split('\n').slice(1)
const results=[]
let prev,game
// Maximum number reached BY k. Stop on the desired dig.
export function frontier(z,b,extra=[],time=4){
  const u={a:b.a,r:b.r,g:b.g,q:[...z.q.slice(2),...extra],rem:z.rem-b.d,H:z.H.slice(b.d)}
  assert.equal(u.q.length,time)
  const scores=[b.d],proofs=[]
  for(let k=1;k<=time;k++){
    const goal=scores.at(-1)-b.d+1
    const r=enumerate(u,goal,k,{budget:10000000})
    if(r.timeout)throw Error('unresolved')
    const route=r.found[0]?.route
    scores.push(scores.at(-1)+Number(!!route))
    proofs.push(route||null)
  }
  return {scores,proofs}
}
function compare(i,t,rejoin){
  const o=game[t].observation,z=matrix(o),start={...z,t:0,d:0}
  function target(j){
    const v=matrix(game[t+j].observation)
    return key({...v,d:z.rem-v.rem})
  }
  const hist=target(2)
  const gated=new Map()
  let actual
  for(const a of moves(z,start)){
    if(!legal(z,start,a))continue
    for(const b of moves(z,a)){
      const h=key(b),pass=b.d&&mass(b.a)<=mass(z.a)
      if(h!==hist&&!pass||!legal(z,a,b))continue
      const rec={...b,pair:[a.step,b.step]}
      if(h===hist)actual=rec
      if(pass&&!gated.has(h))gated.set(h,rec)
    }
  }
  assert(actual&&gated.size&& !gated.has(hist))
  const A=combined(z,[actual])
  const G=combined(z,[...gated.values()])
  const best=G.scores
  function trace({route,calls,excluded}){
    return {route,calls,excluded,keys:witness(o,route)}
  }
  const dug=z.rem-game[t+6].observation.remaining
  assert(dug<=A.scores.at(-1))
  if(rejoin)assert(dug<=best.at(-1))
  return {i,t,rejoin,dug,actual:A.scores,best,
          example:[trace(A),trace(G)]}
}
if(import.meta.filename===process.argv[1]){
  for(const line of records){
    const [id,turn,mode,,,,,hit]=line.split(',')
    if(mode!=='clean')continue
    if(prev!==id){game=lines('../return_path/blind/'+id.padStart(2,'0')+'.jsonl.gz');prev=id}
    results.push(compare(+id,+turn,+hit))
    if(results.length%50===0)console.error(results.length)
  }
  assert.equal(results.length,432)
  console.log(JSON.stringify(results))
}

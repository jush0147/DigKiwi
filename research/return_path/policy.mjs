// Each call receives only a public state, the incumbent move and a public
// one-step engine. No simulation tape or seed. Timing is excluded from choices.
import {begin,returns,moves,key,goal,id,witness} from './paths.mjs'
import {normalize} from '../exit_control/paths.mjs'
import {query} from './query.mjs'
import {move,spawn,predict} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'
import {createInterface} from 'node:readline'

function profile(z,s){
  return [2,3,4,5].flatMap(d=>[d+1,d+2].map(l=>{
    return [...(l===7?z.pool:z.pool[0])].map(p=>{
      const r=goal(z,s,p,d,l)
      return r.timeout?'?':r.found.length?'Y':'N'
    }).join('')
  }))
}

function analyze(o,w,ask,clocks){
  if(o.garbage_rows!==9||!o.hold||o.remaining<12||o.locked>238||o.locked%7===6)return null
  const m=begin(o,w)
  assert(m&&m.z.pool.length>=2)
  const {z,a,obs}=m
  const start=performance.now()
  const second=ask(obs)
  const done=performance.now()
  // The first test is the first hypothetical letter, never the real reveal.
  const one=returns(m,second.slice(0,1))
  const r=one?.choices.length?returns(m,second):null
  const offers=[]
  if(r)for(const {x,paths} of r.choices){
    const keys=witness(o,[x.step])[0]
    const lookup=paths.map(v=>witness(o,[x.step,v])[1])
    const delta=lookup.map((k,j)=>w.inputs.length+second[j].inputs.length-keys.length-k.length)
    offers.push({step:x.step,paths,keys,lookup,delta})
  }
  let take=-1
  for(const [i,v]of offers.entries())
    if(Math.min(...v.delta)>0&&(take<0||Math.min(...v.delta)>Math.min(...offers[take].delta)))take=i
  const ready=performance.now()
  // The rest of this function measures opportunities. It cannot change take.
  const base=offers.length?profile(z,a):null
  for(const [i,v]of offers.entries()){
    const x=r.choices[i].x
    const b=predict(o,v.keys.reduce((p,k)=>move(o,p,k),spawn(o.rows,o.current)))
    assert(!b.refill)
    const alt=obs.map(s=>({...s,hold:x.r,remaining:b.remaining,garbage_rows:b.garbage_rows,rows:b.expected}))
    v.reply=ask(alt)
    const next=[...moves(z,x)]
    v.leaves=v.reply.map((y,j)=>{
      const p=next.find(u=>id(u.step)===normalize(alt[j],y))
      const q=next.find(u=>id(u.step)===id(v.paths[j]))
      assert(p&&q)
      return Number(key(p)!==key(q))
    })
    v.profile=profile(z,x)
  }
  clocks.push([done-start,ready-done,performance.now()-ready])
  return {t:o.locked,pool:z.pool,second,one:one?.choices.length??0,offers,take,base}
}
export {analyze}
if(process.argv[1]===import.meta.filename){
  const host=process.argv[2]
  const rl=createInterface({input:process.stdin,crlfDelay:Infinity})
  for await (const line of rl){
    const [o,w]=JSON.parse(line)
    const clocks=[]
    const proposal=analyze(o,w,obs=>query(host,obs),clocks)
    console.log(JSON.stringify([proposal,clocks[0]]))
  }
}

// Forward BFS and replay helpers from #329. Exhaust the entire example.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
import {observation} from '../exit_map/price.mjs'
const [dir,dest]=process.argv.slice(2)

const traces=[],policies=new Map(),cols=[0,1,2,3,4,5,6,7,8,9],key=v=>v.join('/')
let locks=0
function simulate(initial,tag,word,r,s,h,moves){
  let o=structuredClone(initial)
  const keys=[],holes=[r,s,h,s,h,s,h,s,h,s,h,s,h,s,h,s,h,s,h,s]
  for(const [t,k]of moves.entries()){
    const move=k.split('@').at(-1).split('/').map(Number)
    const [p,rotation,column,y]=move
    const inputs=replay(o,'',[move],false).steps[0].keys
    assert(inputs.length<=40)
    const shown=initial.remaining-o.remaining+o.garbage_rows-initial.garbage_rows
    const history=[tag,t,word.slice(0,Math.min(t,initial.garbage_rows-2)),holes.slice(0,Math.min(shown,3))].join('/')
    const result=JSON.stringify([k,inputs])
    if(policies.has(history))assert.equal(policies.get(history),result)
    policies.set(history,result)
    const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+y,inputs})
    const v=predict(o,landing),a=afterHold(o,inputs[0]==='Hold')
    const rows=v.expected.slice()
    for(let j=0;j<v.refill;j++)rows[v.refill-j-1]=1023^(1<<holes[shown+j])
    o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:a.hold,
      current:a.queue[0],next:[...a.queue.slice(1),word[t]]}
    assert.equal(v.digs,Number(y===-1))
    keys.push(inputs)
    locks++
  }
  assert.equal(initial.remaining-o.remaining,initial.garbage_rows+3)
  traces.push({tag,word,r,s,h,moves,keys})
}
const memo=new Map()
function each(a,g,u,cur,h,spare,next){
  if(!spawn(a,g,h,cur))return
  for(const p of new Set([cur,u])){
    if(!spawn(a,g,h,p))continue
    for(const f of forms[p])for(let y=-1;y<=(spare?a.length:-1);y++){
      if(y<0&&f.rows[0]!==1<<h)continue
      const b=place(a,g,h,f,y)
      if(!b)continue
      const k=key([types.indexOf(p),f.r,f.x,y])
      const id=[k,g,h,...a].join('.')
      if(!memo.has(id))memo.set(id,distance(a,g,h,f,y,false))
      if(memo.get(id)+Number(p!==cur)>40)continue
      next(...b,p===cur?u:cur,k,y<0)
    }
  }
}

const i=88,t=129
const raw=JSON.parse(gunzipSync(readFileSync(dir+'/88.jsonl.gz')).toString().split('\n')[t]).observation
const o=observation(raw)
assert.equal(o.g,3)
const wins=[],route=[]
let old=0
// Until the cut, only original columns can affect movement and all
// playable sources are in the initial six. Then iterate X and R,S,T.
function walk(a,g,u,holes,q,d){
  if(d===6){
    const moves=route.map(z=>z.move),[r,s,h]=[...holes.slice(3)].map(Number)
    const x=q.at(-1)
    wins.push({event:x+r+s+h,route:route.slice()})
    const word=x+o.last.replace(x,'')+types+types
    simulate(raw,'path'+wins.length,word,r,s,h,moves)
    return
  }
  if(d===3&&q.length===6){
    old++
    for(const x of o.last)walk(a,g,u,holes,q+x,d)
    return
  }
  if(d===holes.length){
    for(const c of cols)if(c!==+holes.at(-1))walk(a,g,u,holes+c,q,d)
    return
  }
  each(a,g,u,q[route.length],+holes[d],route.length===d,(b,m,v,move,dig)=>{
    route.push({g,d,hold:u,move})
    walk(b,m,v,holes,q,d+dig)
    route.pop()
  })
}
walk(o.a,o.g,o.held,o.h,o.ready,0)
const by={}
for(const {event,route}of wins)(by[route[0].move]??=[]).push(event)
console.log(by,old,locks)
writeFileSync(dest+'/two.json',JSON.stringify({i,t,o,old,by,wins,traces},null,1)+'\n')

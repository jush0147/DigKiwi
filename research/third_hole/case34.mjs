// Forward enumeration and policy replay, adapted from #315 forward.mjs.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
import {observation} from '../exit_map/price.mjs'
const out=process.argv[2]
const raw=(i,t)=>JSON.parse(gunzipSync(readFileSync(new URL('../essential_moves/blind/'+i+'.jsonl.gz',import.meta.url))).toString().split('\n')[t]).observation
const cols=[...'0123456789'].map(Number)
const key=v=>v.join('/')
const traces=[]
const policies=new Map()
let locks=0
function simulate(initial,tag,word,r,s,h,moves){
  let o=structuredClone(initial)
  const keys=[]
  for(const [t,k]of moves.entries()){
    const move=k.split('/').map(Number)
    const [p,rotation,column,y]=move
    const inputs=replay(o,'',[move],false).steps[0].keys
    assert(inputs.length<=40)
    const shown=initial.remaining-o.remaining+o.garbage_rows-initial.garbage_rows
    // Compare even with irrelevant information suppressed.
    if(t)assert(shown>=3)
    const history=[tag,t,t?word[0]:'?',shown>=1?r:'?',shown>=2?s:'?',shown>=3?h:'?'].join('/')
    const result=JSON.stringify([k,inputs])
    if(policies.has(history))assert.equal(policies.get(history),result)
    policies.set(history,result)
    const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+y,inputs})
    const v=predict(o,landing),a=afterHold(o,inputs[0]==='Hold')
    const rows=v.expected.slice()
    for(let j=0;j<v.refill;j++)rows[v.refill-j-1]=1023^(1<<[r,s,h,s,h,s,h,s,h,s,h,s,h,s,h][shown+j])
    o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:a.hold,
      current:a.queue[0],next:[...a.queue.slice(1),word[t]]}
    assert.equal(v.digs,Number(y===-1))
    keys.push(inputs)
    locks++
  }
  traces.push({tag,letter:word[0],r,s,h,moves,keys})
  return o
}

const initial=raw(34,142),o=observation(initial)
const old=[...o.h].map(Number)
assert.equal(o.h,'410')
const arms={},memo=new Map()
let visits=0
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
function walk(a,g,d,u,r,s,path){
  visits++
  const t=path.length,k=path[0]
  if(d===3&&r===null){
    for(const h of cols)if(h!==old[2])walk(a,g,d,u,h,s,path)
    return
  }
  if(d===4&&s===null){
    const arm=arms[k]??={R:{},S:{},T:{},ends:[]}
    arm.R[r]??=path
    for(const h of cols)if(h!==r)walk(a,g,d,u,r,h,path)
    return
  }
  if(d===5){
    assert.equal(t,6)
    // All openings reaching S are preparations exposing R,S,T and X.
    assert(k.startsWith('1/')&&!k.endsWith('/-1'))
    const arm=arms[k],pair=''+r+s
    arm.S[pair]??=path
    const hits={}
    for(const x of o.last)for(const h of cols)if(h!==s){
      each(a,g,u,x,h,false,(b,m,v,code,dig)=>{
        assert(dig)
        arm.T[x+pair+h]??=path.concat(code)
        hits[x+h]??=code
      })
    }
    arm.ends.push({pair,a,g,u,path,hits})
    return
  }
  const h=old[d]??(d===3?r:s)
  each(a,g,u,o.ready[t],h,t===d,(b,m,v,code,dig)=>{
    walk(b,m,d+dig,v,r,s,path.concat(code))
  })
}
walk(o.a,o.g,0,o.held,null,null,[])
// Use the longest available witness for every reachable R-world.
// Verify nonanticipation over all the resulting key sequences.
const counts={}
for(const [k,arm]of Object.entries(arms)){
  if(!arm.ends.length)continue
  const n=[0,0,0]
  for(const r of cols)if(r!==old[2]&&arm.R[r])for(const s of cols)if(s!==r)
    for(const x of o.last)for(const h of cols)if(h!==s){
      const path=arm.T[x+r+s+h]??arm.S[''+r+s]??arm.R[r]
      const word=x+o.last.replace(x,'')+types
      const end=simulate(initial,k,word,r,s,h,path)
      const digs=initial.remaining-end.remaining
      assert.equal(digs,path.length-1)
      for(let j=0;j<3;j++)n[j]+=Number(digs>=4+j)
    }
  counts[k]=n
  console.log(k,n,Object.keys(arm.T),arm.ends.length)
}
assert.deepEqual(counts,{'1/0/8/1':[1215,90,0],'1/0/5/2':[1620,180,6],'1/0/6/2':[2025,360,2]})
const summary={visits,locks,traces:traces.length,decisions:policies.size,counts}
console.log(summary)
writeFileSync(out+'/case34.json',JSON.stringify({initial,o,arms,summary},null,1)+'\n')
writeFileSync(out+'/case34.gz',gzipSync(traces.map(x=>JSON.stringify(x)+'\n').join('')))

// Adapted from #315 case71.mjs. Traverse through
// seven digs by forward motion, with no value or menu solver.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
const [src,dest]=process.argv.slice(2)
const raw=JSON.parse(gunzipSync(readFileSync(src+'/71.jsonl.gz')).toString().split('\n')[93]).observation
const h=raw.rows.slice(0,5).reverse().map(v=>Math.log2(1023^v))
assert.deepEqual(h,[2,3,5,7,3])
const known=raw.current+raw.next.join('')
assert.equal(known,'SIZOZI')
assert.equal(raw.hold,'J')
const pool='OTSJL'
const letters=[...pool].flatMap(x=>[...pool.replace(x,'')].map(y=>x+y))
const cols=[0,1,2,3,4,5,6,7,8,9]
const answers={},memo=new Map(),paths=[]
function walk(a,g,d,u,path,r,s,w){
  const t=path.length
  if(d===5&&w===null){
    for(const word of letters)for(const i of cols)if(i!==3)walk(a,g,d,u,path,i,s,word)
    return
  }
  if(d===6&&s===null){
    for(const j of cols)if(j!==r)walk(a,g,d,u,path,r,j,w)
    return
  }
  if(d===7){
    const moves=path.map(z=>z.k)
    for(const z of path){
      if(!memo.has(z.key))memo.set(z.key,distance(...z.args,false))
      if(memo.get(z.key)+z.hold>40)return
    }
    const id=w+r+s
    if(w[0]==='L'&&moves[0]==='5/2/0/-1')paths.push({id,moves,a,g,u})
    const first=answers[moves[0]]??={}
    const second=first[moves[1]]??={}
    second[id]??=moves
    return
  }
  const cur=t<6?known[t]:w[t-6],hole=d<5?h[d]:d===5?r:s
  if(!spawn(a,g,hole,cur))return
  for(const p of new Set([cur,u])){
    if(!spawn(a,g,hole,p))continue
    for(const f of forms[p])for(let y=-1;y<=(t===d?a.length:-1);y++){
      if(y<0&&f.rows[0]!==1<<hole)continue
      const b=place(a,g,hole,f,y)
      if(!b)continue
      const k=[types.indexOf(p),f.r,f.x,y].join('/')
      const z={k,key:[k,g,hole,...a].join('.'),args:[a,g,hole,f,y],hold:+(p!==cur)}
      path.push(z)
      walk(...b,d+(y<0),p===cur?u:cur,path,r,s,w)
      path.pop()
    }
  }
}
walk([576],5,0,raw.hold,[],null,null,null)
assert.deepEqual(raw.rows.slice(5).filter(Boolean),[576])
const J='5/2/0/-1',B='3/1/8/1',C='5/1/0/0',wide='3/1/1/-1',left='3/0/0/1'
// S reached in 8 locks. Allow zero or one further preparation AFTER S.
// Until the fourth lock every successful prefix in each arm agrees.
const all=[B,left,'3/1/0/1','3/1/1/1']
const key=(p,f,y)=>[types.indexOf(p),f.r,f.x,y].join('/')
function legal(a,g,h,f,y,swap){
  const k=[g,h,key(f.p,f,y),...a].join('.')
  if(!memo.has(k))memo.set(k,distance(a,g,h,f,y,false))
  return memo.get(k)+Number(swap)<=40
}
function last(a,g,u,c,h){
  if(!spawn(a,g,h,c))return
  for(const p of new Set([c,u])){
    if(!spawn(a,g,h,p))continue
    for(const f of forms[p])if(f.rows[0]===1<<h&&place(a,g,h,f,-1)&&legal(a,g,h,f,-1,p!==c))return key(p,f,-1)
  }
}
function finish({a,g,u},c,d,h){
  const z=last(a,g,u,c,h)
  if(z)return [z]
  if(!spawn(a,g,h,c))return
  for(const p of new Set([c,u])){
    if(!spawn(a,g,h,p))continue
    for(let y=0;y<=a.length;y++)for(const f of forms[p]){
      const b=place(a,g,h,f,y)
      if(!b)continue
      const dig=last(...b,p===u?c:u,d,h)
      if(dig&&legal(a,g,h,f,y,p!==c))return [key(p,f,y),dig]
    }
  }
}

const strategies={},totals=[]
for(const k of all){
  const arm=paths.filter(z=>z.moves[1]===k)
  assert.equal(new Set(arm.map(v=>v.moves.slice(0,4).join(' '))).size,1)
  assert(arm.every(z=>z.g===3&&z.moves.length===8))
  const solutions=strategies[k]={}
  for(const z of arm){
    const [x,y,,s]=z.id
    const available=pool.replace(x,'').replace(y,'')
    for(const c of available)for(const d of available.replace(c,''))for(const h of cols)if(h!==+s){
      const suffix=finish(z,c,d,h)
      if(!suffix)continue
      const id=z.id+c+d+h,sample=z.moves.concat(suffix)
      if(!solutions[id]||solutions[id].length>sample.length)solutions[id]=sample
    }
  }
  const immediate=Object.values(solutions).filter(p=>p.length===9).length
  assert.equal(immediate,k===B?42:0)
  totals.push({k,short:new Set(arm.map(z=>z.id)).size,paths:arm.length,immediate,spare:Object.keys(solutions).length})
}
const traces=[],decisions=new Map()
let locks=0
for(const [tag,list]of Object.entries(strategies))for(const [id,moves]of Object.entries(list)){
  const [x,y,r,s,c,d,h]=id
  const word=x+y+c+d+pool.replace(x,'').replace(y,'').replace(c,'').replace(d,'')+types
  const columns=[+r,+s,+h,+s,+h,+s,+h,+s,+h,+s,+h,+s,+h,+s,+h]
  const keys=[]
  let o=structuredClone(raw)
  for(const [t,k]of moves.entries()){
    const m=k.split('/').map(Number)
    const [p,rotation,column,dr]=m
    const seen=raw.remaining-o.remaining+o.garbage_rows-5
    if(t===1)assert.equal(seen,0)
    if(t>=2)assert(seen>=3)
    const sig=[tag,t,word.slice(0,Math.min(t,4)),columns.slice(0,Math.min(3,seen)).join('')].join('/')
    const inputs=replay(o,'',[m],false).steps[0].keys
    assert(inputs.length<=40)
    const val=JSON.stringify([k,inputs])
    if(decisions.has(sig))assert.equal(decisions.get(sig),val)
    decisions.set(sig,val)
    const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+dr,inputs})
    const v=predict(o,landing),after=afterHold(o,inputs[0]==='Hold')
    const rows=v.expected.slice()
    for(let j=0;j<v.refill;j++)rows[v.refill-j-1]=1023^(1<<columns[seen+j])
    o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:after.hold,
       current:after.queue[0],next:[...after.queue.slice(1),word[t]]}
    keys.push(inputs)
    locks++
    if(t===7)assert.equal(raw.remaining-o.remaining,7)
  }
  assert.equal(raw.remaining-o.remaining,8)
  traces.push({tag,id,moves,keys})
}
const summary={totals,locks,traces:traces.length}
console.log(summary)
writeFileSync(dest+'/tail71.json',JSON.stringify({raw,paths,summary},null,1)+'\n')
writeFileSync(dest+'/tail71.gz',gzipSync(traces.map(v=>JSON.stringify(v)+'\n').join('')))

// Independent of both score recurrences. Enumerate supported landings,
// use forward BFS, stop each shared prefix on the reveal of S.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
import {compile} from './compile.mjs'
import {observation} from '../exit_map/price.mjs'
import {families} from './families.mjs'
const out=process.argv[2]
const raw=(i,t)=>JSON.parse(gunzipSync(readFileSync(new URL('../after_success/blind/'+i+'.jsonl.gz',import.meta.url))).toString().split('\n')[t]).observation
const cols=[...'0123456789'].map(Number)
const bits=m=>cols.filter(s=>m>>s&1)
const key=v=>v.join('/')
const traces=[]
const policies=new Map()
let locks=0
function simulate(initial,tag,word,r,s,moves){
  let o=structuredClone(initial)
  const keys=[]
  for(const [t,k]of moves.entries()){
    const move=k.split('/').map(Number)
    const [p,rotation,column,y]=move
    const inputs=replay(o,'',[move],false).steps[0].keys
    assert(inputs.length<=40)
    const shown=initial.remaining-o.remaining+o.garbage_rows-initial.garbage_rows
    // Compare even with irrelevant information suppressed.
    const history=[tag,t,shown>=1?r:'?',shown>=2?s:'?'].join('/')
    const result=JSON.stringify([k,inputs])
    if(policies.has(history))assert.equal(policies.get(history),result)
    policies.set(history,result)
    const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+y,inputs})
    const v=predict(o,landing),a=afterHold(o,inputs[0]==='Hold')
    const rows=v.expected.slice()
    for(let j=0;j<v.refill;j++)rows[v.refill-j-1]=1023^(1<<((shown+j)%2?s:r))
    o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:a.hold,
      current:a.queue[0],next:[...a.queue.slice(1),word[t]]}
    assert.equal(v.digs,Number(y===-1))
    keys.push(inputs)
    locks++
  }
  traces.push({tag,r,s,moves,keys})
  return o
}
function enumerate(o,r){
  const old=[...o.h].map(Number)
  assert.equal(old.length,3)
  const prefixes=new Map(),reach=new Map()
  let visited=0,winning=0
  function walk(a,g,d,u,path,pre,s){
    visited++
    const t=path.length
    if(d===4&&s===null){
      assert(pre)
      const id=pre.join(' ')
      if(!prefixes.has(id))prefixes.set(id,{pre,first:path,mask:0,wins:{}})
      for(const col of cols)if(col!==r)walk(a,g,d,u,path,pre,col)
      return
    }
    if(d===5){
      winning++
      const z=prefixes.get(pre.join(' '))
      z.mask|=1<<s
      z.wins[s]??=path
      return
    }
    const h=old[d]??(d===3?r:s),cur=o.ready[t]
    if(!spawn(a,g,h,cur))return
    for(const p of new Set([cur,u])){
      if(!spawn(a,g,h,p))continue
      for(const f of forms[p])for(let y=-1;y<=(t===d?a.length:-1);y++){
        if(y<0&&f.rows[0]!==1<<h)continue
        const b=place(a,g,h,f,y)
        if(!b)continue
        const code=key([types.indexOf(p),f.r,f.x,y])
        const id=[code,g,h,...a].join('.')
        if(!reach.has(id))reach.set(id,distance(a,g,h,f,y,false))
        if(reach.get(id)+Number(p!==cur)>40)continue
        const dd=d+(y<0),next=[...path,code]
        assert(b[1]+dd>=4)
        walk(...b,dd,p===cur?u:cur,next,pre??(b[1]+dd>=5?next:null),s)
      }
    }
  }
  walk(o.a,3,0,o.held,[],null,null)
  return {visited,winning,list:[...prefixes.values()]}
}
const source=raw(47,70)
const initial=simulate(source,'prefix','LTI',2,1,['3/1/0/-1','2/2/2/-1','4/1/8/-1'])
const o=observation(initial)
assert.deepEqual(o,{a:[513],g:3,h:'487',ready:'SJILTI',held:'L',last:'OSZJ'})
const proof=enumerate(o,2),U=634
const masks=[...new Set(proof.list.map(p=>p.mask))]
const maximal=masks.filter(m=>!masks.some(n=>m!==n&&(m&~n)===0)).sort((a,b)=>a-b)
assert.deepEqual(maximal,families({...compile(o).tree,move:'root'},2).map(x=>x.m).sort((a,b)=>a-b))
const proper=bits(U).map(excluded=>{
  const m=U^(1<<excluded)
  const z=proof.list.find(p=>(m&~p.mask)===0)
  assert(z)
  for(const s of bits(m)){
    const end=simulate(initial,'omit'+excluded,'OSZJIT',2,s,z.wins[s])
    assert.equal(initial.remaining-end.remaining,5)
  }
  return {excluded,mask:z.mask,pre:z.pre}
})
assert(!masks.some(m=>(U&~m)===0))
const six={source,initial,public:o,r:2,columns:bits(U),proper,maximal,proof}
console.log('six',proof.visited,proof.winning,proof.list.length,proper)
const start=raw(106,14)
const byR=cols.filter(r=>r!==6).map(r=>({r,...enumerate(observation(start),r)}))
const keys=[...new Set(byR.flatMap(v=>v.list.map(p=>p.pre[0])))].sort()
assert.deepEqual(keys,['3/1/1/-1','6/0/7/0'])
const arms=keys.map(k=>{
  const rows=[]
  for(const {r,list}of byR){
    const options=list.filter(z=>z.pre[0]===k)
    if(!options.length)continue
    const union=options.reduce((m,z)=>m|z.mask,0)
    const z=options.reduce((a,b)=>bits(a.mask).length>=bits(b.mask).length?a:b)
    for(const s of cols)if(s!==r){
      const end=simulate(start,k,'IOTSZJ',r,s,z.wins[s]??z.first)
      assert.equal(start.remaining-end.remaining,4+(z.mask>>s&1))
    }
    rows.push({r,union,choice:z.pre,taken:z.mask,available:options.map(p=>p.mask)})
  }
  return {k,rows,R:rows.length*9,upper:rows.reduce((n,v)=>n+bits(v.union).length,0),
      legal:rows.reduce((n,v)=>n+bits(v.taken).length,0)}
})
assert.deepEqual(arms.map(x=>[x.R,x.upper,x.legal]),[[54,24,15],[54,20,20]])
const reversal={start,byR,arms}
const info={replays:traces.length,locks,decisions:policies.size}
console.log(keys,info)
writeFileSync(out+'/examples.json',JSON.stringify({six,reversal,info})+'\n')
writeFileSync(out+'/witness.gz',gzipSync(traces.map(v=>JSON.stringify(v)+'\n').join('')))

// Forward BFS and replay adapted from ../reveal_frontier/examples.mjs. Enumerate supported landings,
// use forward BFS, stop each shared prefix on the reveal of S.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
import {observation} from '../exit_map/price.mjs'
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
  const prefixes=new Map(),reach=new Map(),late=new Set()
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
        if(b[1]+dd<4)late.add(next[0])
        walk(...b,dd,p===cur?u:cur,next,pre??(b[1]+dd>=5?next:null),s)
      }
    }
  }
  walk(o.a,3,0,o.held,[],null,null)
  for(const z of prefixes.values())assert(!late.has(z.pre[0]))
  return {visited,winning,list:[...prefixes.values()]}
}
// Both examples show R after every R-positive first action. For fixed R and opening
// the policy must choose a common path until S becomes visible.
function inspect(i,t){
  const start=raw(i,t),o=observation(start),arms={}
  const proof=cols.filter(r=>r!==Number(o.h.at(-1))).map(r=>({r,...enumerate(o,r)}))
  for(const {r,list}of proof){
    for(const z of list){
      const a=arms[z.pre[0]]??={}
      const group=a[r]??=[]
      if(group.every(v=>v.mask!==z.mask))group.push(z)
    }
  }
  const menus={}
  for(const [k,a]of Object.entries(arms)){
    let choices=[[]]
    for(const [r,g]of Object.entries(a)){
      const good=g.filter(p=>!g.some(v=>p!==v&&!(p.mask&~v.mask)))
      choices=choices.flatMap(c=>good.map(p=>c.concat({r:+r,...p})))
    }
    menus[k]=choices.map((choice,j)=>{
      const R=[],S=[]
      for(const z of choice){
        const r=z.r
        R.push(r)
        for(const s of cols)if(s!==r){
          const end=simulate(start,[i,k,j].join(':'),o.last+types,r,s,z.wins[s]??z.first)
          assert.equal(start.remaining-end.remaining,4+(z.mask>>s&1))
          if(z.mask>>s&1)S.push(''+r+s)
        }
      }
      return {R,S}
    })
  }
  function subset(a,b){return ['R','S'].every(k=>a[k].every(v=>b[k].includes(v)))}
  const keys=Object.keys(menus).sort(([x],[y])=>+y-+x)
  const valid=[]
  for(let m=1;m<1<<keys.length;m++){
    const selected=keys.filter((k,j)=>m>>j&1)
    if(Object.values(menus).flat().every(a=>selected.some(k=>menus[k].some(b=>subset(a,b)))))valid.push(selected)
  }
  const smallest=valid.filter(v=>v.length===Math.min(...valid.map(w=>w.length)))
  console.log(i,JSON.stringify(menus),JSON.stringify(smallest))
  return {i,t,start,o,proof,menus,smallest}
}
const data=[inspect('05',92),inspect('02',122)]
const summary={locks,replays:traces.length,distinct:policies.size}
console.log(summary)
writeFileSync(out+'/forward.json',JSON.stringify({data,summary})+'\n')
writeFileSync(out+'/keys.gz',gzipSync(traces.map(v=>JSON.stringify(v)+'\n').join('')))

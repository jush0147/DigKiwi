import {spawn} from '../first_split/engine.mjs'
// Post-trial inverse lookup for one known no-ordinary-clear handoff.
// Keep a synthetic row at -1 for *both* digs. Columns of consecutive
// holes differ. An inverse geometry still needs a physical replay.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {mass,lock,normalize} from '../exit_control/paths.mjs'
import {begin,returns,key,moves,legal,id} from './paths.mjs'

const ordered=pts=>pts.sort(([y,x],[v,u])=>y-v||x-u)
const hash=pts=>ordered(pts).join('/')
const offset=pts=>[Math.min(...pts.map(p=>p[0])),Math.min(...pts.map(p=>p[1]))]
const shift=(pts,y,x)=>pts.map(([i,j])=>[i+y,j+x])
const cells=(f,y)=>f.rows.flatMap((m,i)=>Array.from({length:10},(_,x)=>x).filter(x=>m>>x&1).map(x=>[i+y,x]))
const canonical=new Map()
for(const p of types)for(const f of forms[p])canonical.set(hash(cells(f,0)),f)
const lookup=new Map()
const table=JSON.parse(readFileSync(new URL('results/tilings.json',import.meta.url)))
for(const v of table.ambiguous){
  const parts=v.splits.flatMap(a=>[a,v.union.filter(p=>!a.some(q=>p.join()===q.join()))])
  lookup.set(v.types+hash(v.union),parts)
}
function response(z,s,pts){
  const [y]=offset(pts)
  const f=canonical.get(hash(shift(pts,-y,0)))
  const p=f.p,cur=z.q[s.t]
  if(p!==cur&&p!==s.r)return
  if(y<0&&f.rows[0]!==1<<z.H[s.d])return
  const dest=lock(s.a,s.g,z.H[s.d],f,y,z.rem-s.d)
  if(!dest)return
  const v={a:dest[0],g:dest[1],r:p===cur?s.r:cur,d:s.d+Number(y<0),t:s.t+1,
           step:[types.indexOf(p),f.r,f.x,y],f}
  if(!spawn(s.a,s.g,z.H[s.d],cur)||!spawn(s.a,s.g,z.H[s.d],p))return
  if(legal(z,s,v))return v
}
function decode(m,b){
  const {z,root,a}=m
  const A=cells(a.f,a.step[3]),B=cells(b.f,b.step[3]),u=[...A,...B]
  const [y,x]=offset(u)
  const inv=[a.f.p,b.f.p].sort().join('')
  const parts=lookup.get(inv+hash(shift(u,-y,-x)))
  const set=parts?parts.map(v=>shift(v,y,x)):[A,B]
  const out=[]
  for(let i=0;i<set.length;i++){
    const s=response(z,root,set[i])
    if(!s||key(s)===key(a))continue
    const t=response(z,s,set[i^1])
    if(t&&key(t)===key(b))out.push(id(s.step))
  }
  return [out.sort(),set.length]
}
const stats={endpoints:0,clear:0,decoded:0,tests:0,ambiguous:0,other_firsts:0,hist:[0,0,0,0],two_digs:0}
const folder=process.argv[2]
for(let i=0;i<64;i++){
  const file=s=>gunzipSync(readFileSync(folder+'/'+String(i).padStart(2,'0')+s)).toString()
  const rows=file('.jsonl.gz').trim().split('\n').map(JSON.parse)
  const [log]=JSON.parse(file('.json.gz'))
  for(const [t,e] of log.entries()){
    if(!e)continue
    const {observation:o,decision:w}=rows[t]
    const m=begin(o,w),{z,a}=m
    const replies=[...moves(z,a)]
    const seen=new Set()
    for(const d of e.second){
      const b=replies.find(v=>id(v.step)===normalize(m.obs[0],d))
      if(seen.has(key(b)))continue
      seen.add(key(b))
      stats.endpoints++
      if(mass(b.a)+b.d!==mass(z.a)+8){stats.clear++;continue}
      const full=returns(m,[d]).choices.map(v=>id(v.x.step)).sort()
      const [fast,count]=decode(m,b)
      assert.deepEqual(fast,full)
      stats.decoded++
      stats.ambiguous+=Number(count===4)
      stats.tests+=count
      stats.other_firsts+=fast.length
      stats.hist[fast.length]++
      stats.two_digs+=Number(b.d===2)
    }
  }
}
console.log(JSON.stringify(stats,null,2))

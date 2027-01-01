// Exploratory only. Keep the late deadline, require one additional dig.
// R and S denote the first and second hidden holes in their original order.
import {enumerate,weight,decode} from './routes.mjs'
import {matrix,lock} from '../exit_control/paths.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
import {bound} from '../shortfall/quick.mjs'
import {types,forms} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
const mass=Array.from({length:1024},(_,m)=>Array.from({length:10},(_,x)=>weight(x)*((m>>x)&1)).reduce((a,b)=>a+b))
const dig=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const orders=['ELN','LEN','NEL','ENL','LNE','NLE']
function better(u,v,i){
  for(const c of orders[i]){
    const k='ELN'.indexOf(c)
    if(u[k]!==v[k])return u[k]>v[k]?u:v
  }
  return u
}
function analyze(o,reg){
  const {q,a:A,g:G,H,r,rem}=matrix(o)
  const {root,bag,unit,L}=enumerate(o)
  const initial={a:A,g:G,d:0,held:r,j:0}
  const moveMemo=new Map(),memo=new Map()
  function legal(a,g,h,c,p,f,y){
    if(!spawn(a,g,h,c)||!spawn(a,g,h,p))return false
    if(open(a,g,f,y))return true
    const k=[g,h,p,f.r,f.x,y,...a].join()
    if(!moveMemo.has(k))moveMemo.set(k,distance(a,g,h,f,y,false))
    return moveMemo.get(k)+Number(c!==p)<=40
  }
  function follow({a,g,d,held,j},key,w='',R=-1){
    const [pi,rot,x,y]=decode(key),p=types[pi]
    const c=j<6?q[j]:w[j-6]
    assert(p===c||p===held)
    const f=forms[p].find(z=>z.r===rot&&z.x===x)
    const [b,v]=lock(a,g,d===G?R:H[d],f,y,rem-d)
    return {a:b,g:v,d:d+Number(y<0),held:p===c?held:c,j:j+1}
  }
  // All relevant letters and R are now public. S becomes public before
  // the last dig. Union masks only after S is revealed.
  function search(st,w,R,S=-1){
    const {a,g,d,held,j}=st
    if(d===G+2)return 1<<S
    const spare=d+1-j
    if(spare<0)return 0
    const key=[g,d,j,held,w,R,S,...a].join()
    if(memo.has(key))return memo.get(key)
    const mask=step(st,w,R,S,spare)
    memo.set(key,mask)
    return mask
  }
  function step(st,w,R,S,spare){
    const {a,g,d,held,j}=st
    const seen=g+d>G+1,all=1023^(1<<R)
    if(d===G+1&&S===-1){
      assert(seen)
      let m=0
      for(let s=0;s<10;s++)if(s!==R)m|=search(st,w,R,s)
      return m
    }
    const h=d<G?H[d]:d===G?R:S,c=j<6?q[j]:w[j-6]
    if(bound({a,h:1<<h})>spare)return 0
    let best=0
    for(const p of c===held?[c]:[c,held])for(let y=-1;y<=(spare?a.length:-1);y++){
      for(const f of y<0?dig[p][h]:forms[p]){
        const b=lock(a,g,h,f,y,rem-d)
        if(!b)continue
        const m=search({a:b[0],g:b[1],d:d+Number(y<0),held:c===p?held:c,j:j+1},w,R,S)
        if(!(m&~best)||!legal(a,g,h,c,p,f,y))continue
        if(seen)best|=m
        else if(mass[m]>mass[best])best=m
        if(best===all||S!==-1&&best)return best
      }
    }
    return best
  }
  // At a collapsed leaf any positive N plan is also an E and L win
  // for every S. If S was hidden, keep one successful continuation to
  // R as a fallback on every S branch that cannot reach N.
  function solve(n,st){
    const table=new Map()
    const seenS=st.g+st.d>G+1
    assert.equal(n.seen,st.g+st.d>G)
    const label=(w,r,s)=>w.slice(0,n.j)+(n.seen?r:'?')+(seenS?s:'?')
    if(n.ends){
      for(const [i,path]of n.ends){
        const w=bag[Math.floor(i/10)],R=i%10
        const mask=path.length<L?search(st,w,R):0
        const scale=weight(R)*272/(18-weight(R))
        for(let S=0;S<10;S++)if(S!==R){
          const id=label(w,R,S)
          const m=scale*weight(S)
          if(!table.has(id))table.set(id,orders.map(()=>[0,0,0]))
          for(const v of table.get(id)){
            if(path.length<L)v[0]+=m
            v[1]+=m
            if(mask>>S&1)v[2]+=m
          }
        }
      }
      return table
    }
    for(const [k,child]of n.moves){
      const part=new Map()
      for(const [id,list]of solve(child,follow(st,k))){
        const key=label(id.slice(0,-2),id.at(-2),id.at(-1))
        if(!part.has(key))part.set(key,orders.map(()=>[0,0,0]))
        const sums=part.get(key)
        list.forEach((v,i)=>v.forEach((x,j)=>{sums[i][j]+=x}))
      }
      for(const [id,list]of part){
        const old=table.get(id)
        table.set(id,old?list.map((v,i)=>better(v,old[i],i)):list)
      }
    }
    return table
  }
  const scores=Object.fromEntries(solve(root,initial).get('??').map((v,i)=>[orders[i],v]))
  const fixed=[]
  for(const [idx,order]of ['ELN','LEN'].entries()){
    assert.deepEqual(scores[order].slice(0,2),reg.pairs.at(-idx).map(x=>272*x))
    if(!reg.policies)continue
    let count=0
    for(const [i,path]of reg.policies[idx].worlds){
      if(path.length===L)continue
      const w=bag[Math.floor(i/10)],R=i%10
      const st=path.reduce((a,k)=>follow(a,k,w,R),initial)
      assert.equal(st.d,G+1)
      count+=weight(R)*272/(18-weight(R))*mass[search(st,w,R)]
    }
    assert(count<=scores[order][2])
    fixed.push(count)
  }
  assert.equal(scores.ENL[0],scores.ELN[0])
  assert.equal(scores.LNE[1],scores.LEN[1])
  for(const v of Object.values(scores)){
    assert(v[2]<=v[0]&&v[0]<=v[1]&&v[1]<=unit*272&&v[2]<=scores.NEL[2])
    assert(reg.pairs.some(([e,l])=>v[0]<=272*e&&v[1]<=272*l))
  }
  return {unit:unit*272,scores,fixed}
}
const read=f=>gunzipSync(readFileSync('blind/'+f+'.gz')).toString()
for(let i=0;i<128;i++){
  const s=String(i).padStart(2,'0')
  const rows=JSON.parse(read(s+'.json'))
  for(const v of rows){
    if(!v.policies&&!(i===19&&v.t===56))continue
    const o=JSON.parse(read(s+'.jsonl').split('\n')[v.t]).observation
    console.log(JSON.stringify({i,t:v.t,g:v.g,first:!!v.policies,...analyze(o,v)}))
  }
}

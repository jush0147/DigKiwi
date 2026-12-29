// Post hoc. Lift BOTH restrictions after a specified dig. The earliest
// permitted use is still the public reveal. Start at the S dig and move
// the cutoff back one dig at a time. Check both extremes on every arm.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {compile} from './cut.mjs'
import {machine,index} from './edges.mjs'
import {types} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {signals} from './signals.mjs'
const rounded=process.argv.includes('--rounded')
const [dir,dest=dir]=process.argv.slice(2).filter(a=>a!=='--rounded')
prepare()
const load=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const data=dest===dir?load('values'):load('queries').map(({i,t,o,wide})=>{
  const {arms,scores,v:{unit}}=signals(o,compile(o))
  return {i,t,o,unit,wide,arms,scores}
})
const sum=(m,k,v)=>m.set(k,(m.get(k)||0)+v)
const max=(m,k,v)=>m.set(k,Math.max(m.get(k)||0,v))
// For rounded holes, integer mass per word is (18-q_prev)*272^2.
// Collapse the R and S factors separately. T stays a 10-bit mask.
const q=h=>+h===0||+h===9?1:2
const factor=h=>q(h)===1?16:34
const prefix=id=>rounded?factor(id.at(-2))*factor(id.at(-1)):1
const weight=h=>rounded?q(h):1
const mass=mask=>rounded?2*count[mask]-count[mask&513]:count[mask]
const size=(id,a)=>prefix(id)*a.reduce((n,v)=>n+mass(v),0)
for(let prev=0;prev<10;prev++){
  let n=0
  for(let r=0;r<10;r++)if(r!==prev)for(let s=0;s<10;s++)if(s!==r)
    n+=size(''+r+s,[1023^(1<<s)])
  assert.equal(n,rounded?(18-q(prev))*272**2:729)
}
function append(m,k,masks){
  if(!m.has(k))m.set(k,masks.map(()=>0))
  const u=m.get(k)
  for(const [j,v]of masks.entries())u[j]|=v
}
function scan({i,t,o,arms,wide,unit}){
  const rep=compile(o)
  if(rounded)unit=unit/729*(18-q(o.h.at(-1)))*272**2
  const {state,through,last}=machine({})
  // Each R edge already specifies a legal route up to that dig.
  // Within one such choice we may use both signals for S once R is past.
  function leaf(n){
    const a=state(n.a,n.g),u=index(n.u),free=n.t===o.g
    const afterS=new Map(),afterR=new Map(),full=new Map()
    for(const w of rep.W){
      if(n.x&&w[0]!==n.x)continue
      const q=[...(o.ready+w).slice(n.t)].map(index)
      let letters=o.last
      for(const p of w)letters=letters.replace(p,'')||types
      through(a,u,q[0],q[1],free,(r,b,v,l)=>{
        if(r===+o.h.at(-1))return
        const partial=new Map()
        through(b,v,q[l],q[l+1],free&&l===1,(s,c,z,m)=>{
          if(s===r)return
          const current=free&&l+m===2?q[2]:-1
          const row=[...letters].map(x=>last(c,z,current,index(x))&~(1<<s))
          if(!row.some(Boolean))return
          const k=w+'/'+r+s
          max(afterS,k,size(k,row))
          append(partial,k,row)
          for(const [e,mask]of row.entries())if(mask)full.set(w+letters[e]+'/'+r+s,mask|(full.get(w+letters[e]+'/'+r+s)||0))
        })
        for(const [k,row]of partial)max(afterR,k,size(k,row))
      })
    }
    return {afterS,afterR,full}
  }
  function backup(n,parent,k){
    const enabled=parent.d+k>=o.g
    const letters=Math.min(parent.t,o.g-3+Number(enabled))
    const holes=Math.min(parent.g+parent.d-o.g,2+Number(enabled))
    const m=new Map()
    function add(label,val){
      const [w,h]=label.split('/')
      sum(m,w.slice(0,letters)+'/'+h.slice(0,holes),val)
    }
    if(n.children){
      const best=new Map()
      for(const c of n.children)for(const [id,v]of backup(c,n,k))max(best,id,v)
      for(const [id,v]of best)add(id,v)
    }else{
      const z=n.table??=leaf(n)
      if(k<0){
        for(const [id,v]of k===-2?z.afterS:z.afterR)add(id,v)
      }else for(const [id,v]of z.full){
        if(holes<3)add(id,prefix(id)*mass(v))
        else for(let h=0;h<10;h++)if(v>>h&1)add(id+h,prefix(id)*weight(h))
      }
    }
    return m
  }
  function pool(n,m){
    if(n.children)for(const c of n.children)pool(c,m)
    else for(const [k,v]of n.table.full)m.set(k,v|(m.get(k)||0))
  }
  const moves={},upper={}
  for(const c of rep.tree.children)if(arms[c.move]){
    const m=moves[c.move]=Array.from({length:9},(_,j)=>backup(c,rep.tree,j-2).get('/')||0)
    const union=new Map()
    pool(c,union)
    upper[c.move]=0
    for(const [id,v]of union)upper[c.move]+=size(id,[v])
    assert(upper[c.move]>=m[8]&&upper[c.move]<=unit)
    assert(m.every((v,j)=>j===0||v>=m[j-1]))
    if(!rounded){
      assert.equal(m[0],arms[c.move][0])
      assert.equal(m[8],arms[c.move][3])
    }else{
      assert.equal(m[8]>0,arms[c.move][3]>0)
      assert(Number.isSafeInteger(unit))
    }
  }
  const values=Array.from({length:9},(_,j)=>Math.max(...Object.values(moves).map(m=>m[j])))
  return {i,t,unit,g:o.g,wide,moves,upper,values}
}
const rows=data.filter(z=>z.scores[3]>0).map(scan)
const n=JSON.parse(readFileSync(dir+'/draw.json')).seeds.length
const queries=Array(n).fill(0)
for(const z of data)queries[z.i]++
const gain=rows.filter(z=>z.values[0]<z.values[8])
function tally(a,f){
  const selected=a.filter(f)
  return [selected.length,new Set(selected.map(v=>v.i)).size]
}
function part(a){
  const full=z=>z.values[8]
  const multi=z=>Object.values(z.moves).filter(m=>m[8]).length>1
  const stages=['S','R','cut',1,2,3,4,5,6].map((label,j)=>{
    const bad=z=>z.values[j]<full(z)
    const regret=a.reduce((v,z)=>v+(full(z)-z.values[j])/z.unit/queries[z.i],0)/n
    const best=z=>Object.keys(z.moves).filter(k=>z.moves[k][j]===z.values[j])
    const forced=z=>best(z).every(k=>z.moves[k][8]<full(z))
    const unsafe=z=>best(z).some(k=>z.moves[k][8]<full(z))
    const cert=z=>best(z).some(k=>Object.keys(z.moves).every(h=>k===h||z.upper[h]<=z.values[j]))
    return {label,forced:tally(a,forced),unsafe:tally(a,unsafe),
            certified_multi_T:tally(a,z=>multi(z)&&cert(z)),below:tally(a,bad),strict_step:tally(a,z=>j&&z.values[j]>z.values[j-1]),regret}
  })
  return {n:a.length,multi_S:tally(a,z=>Object.keys(z.moves).length>1),multi_T:tally(a,multi),
          wide_optimal:tally(a,z=>z.moves[z.wide]?.[8]===full(z)),stages}
}
const summary={positive:part(rows),gain:part(gain)}
console.log(summary.positive.stages.map(z=>[z.label,z.below[0],z.forced[0],z.unsafe[0],z.certified_multi_T[0]]))
writeFileSync(dest+(rounded?'/rounded.json':'/delay.json'),JSON.stringify({summary,rows})+'\n')

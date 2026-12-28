import {types, forms} from '../last_source/solver.mjs'
import {spawn, place, open, distance} from '../first_split/engine.mjs'
import assert from 'node:assert/strict'

export const bit=p=>1<<types.indexOf(p)
export const count=Array.from({length:1024},(_,m)=>m.toString(2).split('1').length-1)
export const letters=m=>[...types].filter(p=>m&bit(p))
const row=()=>[0,0,0,0,0,0,0]
const slots=Array.from({length:128},(_,m)=>letters(m).map(p=>types.indexOf(p)))
const holes=Object.fromEntries([...types].map(p=>
  [p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const none={hit:row(),ways:[]}

// Each row indexed by X is a 7-bit mask of Y. After step one both
// are public. At step one preserve the entire menu of relations.
export function solve(z,w,model='keys',single=0,target=5-z.dig,workspace=null) {
  assert.equal(z.q.length,5)
  assert([4,5,6].includes(target))
  assert.equal(z.h.length,target)
  assert(w.g>=target&&w.g<=9)
  assert([0,1].includes(z.dig))
  assert(z.held&&z.mask)
  assert(['keys','free','gravity'].includes(model))
  const xs=single||z.mask
  assert(!(xs&~z.mask))
  const all=row(),H=[...z.h].map(Number)
  for(const k of slots[xs])all[k]=(z.mask^(1<<k))||127
  // Optional batch mode computes only row maxima and the union.
  // Keep all comparison queries in a workspace local to this position.
  const scope=[model,z.q,z.mask,z.h,target].join('/')
  if(workspace&&!workspace.has(scope))workspace.set(scope,new Map())
  if(workspace&&!workspace.has(model))workspace.set(model,new Map())
  const memo=workspace?workspace.get(scope):new Map()
  const walks=workspace?workspace.get(model):new Map(),roots=[]
  let unsolved=xs
  const stats={calls:0,states:0,edges:0,bfs:0}
  // X does not enter the physical state before lock 6. Y enters
  // only at lock 7. Group sources when a held piece ends the task.
  function visit(a,g,t,d,held,X) {
    stats.calls++
    const left=7-target-t+d,h=H[d]
    assert(left>=0&&t<7&&d<target)
    let need=0
    for(let i=0;(a[i]>>h)&1;i++)need+=10-count[a[i]]
    if(need>4*left)return none
    const id=[t,d,g,held,X,...a].join('/')
    if(t&&memo.has(id))return memo.get(id)
    stats.states++
    const hit=row(),ways=[]
    let outstanding=0
    for(const k of slots[X])outstanding+=count[all[k]]
    const last=t===6,done=d===target-1
    const choices=t<5?[z.q[t]]:last?[null]:letters(X)
    outer:for(const cur of choices) {
      const Z=t===5?bit(cur):X
      const i=slots[Z][0]
      let ys=last?all[i]:0
      if(!last&&!spawn(a,g,h,cur))continue
      if(last)for(const p of letters(ys))if(!spawn(a,g,h,p))ys^=bit(p)
      const pieces=last?[held,...letters(ys&~bit(held))]:cur===held?[cur]:[cur,held]
      for(const p of pieces) {
        if(!spawn(a,g,h,p))continue
        const active=last&&p!==held?ys&bit(p):ys
        if(last&&!(active&~hit[i]))continue
        const mustFill=left===1&&(a[0]>>h&1)
        for(let y=-1;y<=(mustFill?0:left?a.length:-1);y++)
        for(const f of y<0?holes[p][h]:forms[p]){
          if(mustFill&&y===0&&(f.rows[0]^a[0])!==1023)continue
          const b=place(a,g,h,f,y)
          if(!b)continue
          stats.edges++
          const end=done&&y===-1
          const sub=end?null:visit(b[0],b[1],t+1,d+Number(y===-1),p===cur?held:cur,Z)
          let relevant=false
          for(const k of slots[Z]){
            const m=end?(last?active:all[k]):sub.hit[k]
            if(m&(t===0?127:~hit[k])){relevant=true;break}
          }
          if(!relevant)continue
          let limit=127
          if(model!=='free'&&!open(a,g,f,y)){
            const key=[g,h,p,f.r,f.x,y,...a].join('/')
            if(!walks.has(key)){
              stats.bfs++
              walks.set(key,distance(a,g,h,f,y,model==='gravity'))
            }
            const n=walks.get(key)
            if(!Number.isFinite(n))continue
            if(n===40&&model==='keys'){
              if(last)limit=bit(p)
              else if(p!==cur)continue
            }
          }
          const step=[types.indexOf(p),f.r,f.x,y],add=row()
          for(const k of slots[Z]) {
            const m=end?(last?active&limit:all[k]):sub.hit[k]
            add[k]=m&(t===0?127:~hit[k])
            outstanding-=count[m&~hit[k]]
            hit[k]|=m
          }
          if(!add.some(Boolean))continue
          if(t===0){
            roots.push({step,hit:add,sub})
            // A different move can be chosen per revealed letter.
            if(workspace){
              for(const k of slots[unsolved])if(add[k]===all[k])unsolved^=1<<k
              if(!unsolved)break outer
            }
          }
          else ways.push({step,hit:add,sub})
          if(t&&outstanding===0)break outer
        }
      }
    }
    const result={hit,ways}
    if(t)memo.set(id,result)
    return result
  }
  const union=visit(w.cap,w.g,0,0,z.held,xs).hit
  const fixed=Math.max(0,...roots.map(r=>r.hit.reduce((s,m)=>s+count[m],0)))
  const legal=slots[xs].reduce((s,k)=>s+Math.max(0,...roots.map(r=>count[r.hit[k]])),0)
  const oracle=union.reduce((s,m)=>s+count[m],0)
  const total=all.reduce((s,m)=>s+count[m],0)
  assert(fixed<=legal&&legal<=oracle&&oracle<=total)
  if(workspace)return {all,union,legal,oracle,total,stats}
  return {all,roots,union,fixed,legal,oracle,total,stats}
}

export function path(start,k,y) {
  const route=[]
  for(let r=start;r;){
    assert(r.hit[k]&bit(y))
    route.push(r.step)
    if(!r.sub)break
    r=r.sub.ways.find(w=>w.hit[k]&bit(y))
    assert(r)
  }
  return route
}

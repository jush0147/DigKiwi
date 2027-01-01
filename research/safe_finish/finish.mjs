// Deterministic certificate search from public observations.
// A table retains one shortest route per (first, second, X, Y).
import {matrix,lock,normalize} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
import {bound} from '../shortfall/quick.mjs'
import assert from 'node:assert/strict'
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const cut=Symbol('cut')
export function words(pool){
  return [...pool].flatMap(x=>[...(pool.replace(x,'')||types)].map(y=>x+y))
}
const key=(f,y)=>[types.indexOf(f.p),f.r,f.x,y]
export function search(o,d,L,limit=80000){
  const {a,g,q,H,r,pool}=matrix(o)
  assert(g===o.remaining&&g>=3&&g<=L&&L<=8&&r)
  const ref=normalize(o,d),bag=words(pool)
  const stats={nodes:0,checks:0,cut:false}
  const paths=new Map(),stack=[],memo=new Map()
  const inc=Array(bag.length).fill(L+1)
  let stop=false
  function valid(s){
    if(s.ok!==undefined)return s.ok
    const {a,g,h,f,y,c}=s
    if(!spawn(a,g,h,f.p)||!spawn(a,g,h,c))return s.ok=false
    if(open(a,g,f,y))return s.ok=true
    const id=[g,h,f.p,f.r,f.x,y,...a].join()
    if(!memo.has(id)){stats.checks++;memo.set(id,distance(a,g,h,f,y,false))}
    return s.ok=memo.get(id)+Number(c!==f.p)<=40
  }
  function save(t,stem,indices,fixed){
    const first=stem[0],second=stem[1]
    const known=paths.get(first)?.get(second)
    if(known&&indices.every(i=>known[i]&&known[i].length<=t))return
    if(!stack.every(valid))return
    if(!paths.has(first))paths.set(first,new Map())
    if(!known)paths.get(first).set(second,Array(bag.length))
    const slots=paths.get(first).get(second)
    const route=stack.map(s=>s.step)
    for(const i of indices){
      if(fixed)inc[i]=Math.min(inc[i],t)
      if(!slots[i]||slots[i].length>t)slots[i]=route
    }
    if(t<=6)stop=true
  }
  const all=bag.map((_,i)=>i)
  const byX=[...pool].map(x=>all.filter(i=>bag[i][0]===x))
  function visit(a,g,t,r,deadline,stem,set,fixed){
    if(++stats.nodes>limit)throw cut
    if(!g){save(t,stem,set,fixed);return}
    const spare=deadline-t-g,h=H[H.length-g]
    if(spare<0||bound({a,h:1<<h})>spare)return
    if(t>=2){
      const known=paths.get(stem[0])?.get(stem[1])
      if(known&&set.every(i=>known[i]&&known[i].length<=deadline))return
    }
    const branches=t<6?[set]:t===6?byX:set.map(i=>[i])
    for(const subset of branches){
      const c=t<6?q[t]:bag[subset[0]][t-6]
      for(let y=-1;y<=(spare?a.length:-1);y++){
        if(y>0&&spare===1&&(a[0]>>h&1))break
        for(const p of c===r?[c]:[c,r]){
          for(const f of y<0?digs[p][h]:forms[p]){
            if(y===0&&spare===1&&(a[0]>>h&1)&&(a[0]|f.rows[0])!==1023)continue
            if(!t&&((key(f,y).join('/')===ref)!==fixed))continue
            const b=lock(a,g,h,f,y,g)
            if(!b)continue
            const step=key(f,y)
            stack.push({a,g,h,f,y,c,step})
            visit(b[0],b[1],t+1,p===c?r:c,deadline,t<2?[...stem,step.join('/')]:stem,subset,fixed)
            stack.pop()
            if(stop)return
          }
        }
      }
    }
  }
  let limitDone=g-1,complete=g-1
  try{
    for(let h=g;h<=L;h++){
      visit(a,g,0,r,h,[],all,true)
      limitDone=h
      if(stop)break
      visit(a,g,0,r,h,[],all,false)
      complete=h
      if(stop)break
      if(h===7&&inc.every(v=>v<=7))break
    }
  }catch(e){if(e!==cut)throw e;stats.cut=true}
  return {ref,paths,inc,bag,byX,stats,limitDone,complete,L}
}

// Solve the per-letter constraints before optimizing gain. Missing paths
// represent a capped cost of h+1, not a proof of impossibility for rivals.
export function choose(result,h){
  const {ref,paths,inc,bag,byX,limitDone}=result
  assert(h<=limitDone)
  const base=inc.map(x=>Math.min(x,h+1))
  let best=null
  for(const [first,second]of paths){
    if(first===ref)continue
    const plan=Array(bag.length).fill(null)
    let okay=true,total=0
    for(const ids of byX){
      let sel=null,top=-1
      for(const route of second.values()){
        let gain=0
        for(const j of ids){
          const diff=base[j]-Math.min(route[j]?.length??h+1,h+1)
          if(diff<0){gain=-1;break}
          gain+=diff
        }
        if(gain>top){top=gain;sel=route}
      }
      if(!sel){okay=false;break}
      total+=top
      for(const j of ids)if(sel[j]?.length<=h)plan[j]=sel[j]
    }
    if(!okay||!total)continue
    const full=plan.every(Boolean)
    if(!best||Number(full)>Number(best.full)||full===best.full&&total>best.total)
      best={h,first,base,plan,full,total,bag}
  }
  return best
}

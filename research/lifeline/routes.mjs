// First enumerate landing sequences without branching on future draws.
// The suffix can spend the kept piece once plus distinct tiles of a partial bag.
import {matrix,lock} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance} from './floor.mjs'
import {bound} from '../shortfall/quick.mjs'
import assert from 'node:assert/strict'
const holes=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
export function words(pool,n){
  return n?[...pool].flatMap(p=>words(pool.replace(p,''),n-1).map(w=>p+w)):['']
}
const fact=n=>n?n*fact(n-1):1

export function enumerate(o,L,emit=null){
  const z=matrix(o),u=Math.max(0,L-6),m=z.pool.length
  assert(z.g===z.rem&&z.g>0&&u<=Math.min(m,6)&&z.q.length===6)
  const bag=words(z.pool,u)
  const stats={nodes:0,areaCut:0,geometric:0,unreachable:0,stock:0,tight:0}
  const path=[],list=[],cache=new Map(),subsets=new Map()
  function finish(kept){
    stats.geometric++
    let conditional=false
    for(const [i,e]of path.entries()){
      const {a,g,h,f,y}=e
      const k=[g,h,f.p,f.r,f.x,y,...a].join('/')
      if(!cache.has(k))cache.set(k,distance(a,g,h,f,y,false))
      e.cost=cache.get(k)
      if(!spawn(a,g,h,f.p)||e.cost>40||i<6&&
         (!spawn(a,g,h,z.q[i])||e.cost+Number(z.q[i]!==f.p)>40)){
        stats.unreachable++
        return
      }
      if(i>=6&&(e.cost===40||[...z.pool].some(p=>!spawn(a,g,h,p))))conditional=true
    }
    const due={}
    let free=kept,n=0,ways=1
    for(let i=6;i<path.length;i++){
      const p=path[i].f.p
      if(p===free){free=null;continue}
      assert(z.pool.includes(p)&&!(p in due))
      due[p]=i-5
      ways*=i-5-n
      n++
    }
    ways*=fact(m-n)/fact(m-u)
    const signature=JSON.stringify(due)
    if(!conditional&&subsets.has(signature))return save(subsets.get(signature))
    const indices=[]
    let total=0
    for(const [j,w]of bag.entries()){
      if(Object.keys(due).some(p=>!w.slice(0,due[p]).includes(p)))continue
      total++
      if(conditional&&path.slice(6).some(({a,g,h,f,cost},i)=>
          !spawn(a,g,h,w[i])||cost+Number(f.p!==w[i])>40))continue
      indices.push(j)
    }
    assert.equal(ways,total)
    if(conditional)stats.tight++
    if(!indices.length){stats.stock++;return}
    if(!conditional)subsets.set(signature,indices)
    save(indices)
    function save(indices){
      const steps=path.map(({f,y})=>[types.indexOf(f.p),f.r,f.x,y])
      const result={steps,kept:kept??null,due,indices}
      if(emit)emit(result)
      else list.push(result)
    }
  }
  function visit(a,g,t,d,r,left,kept){
    stats.nodes++
    if(!g)return finish(kept)
    const spare=L-t-g,h=z.H[d]
    if(spare<0||bound({a,h:1<<h})>spare){stats.areaCut++;return}
    if(t===6){kept=r;left=r+z.pool}
    const cur=z.q[t]
    for(const p of t>=6?new Set(left):cur===r?[r]:[cur,r]){
      for(let y=-1;y<=(spare?a.length:-1);y++)for(const f of y<0?holes[p][h]:forms[p]){
        const b=lock(a,g,h,f,y,g)
        if(!b)continue
        path.push({a,g,h,f,y})
        visit(b[0],b[1],t+1,d+Number(y<0),p===cur?r:cur,t>=6?left.replace(p,''):null,kept)
        path.pop()
      }
    }
  }
  visit(z.a,z.g,0,0,z.r,null,null)
  return {pool:z.pool,u,L,bag,stats,list}
}

// Return one optimal assignment of winning worlds to routes. At layer t,
// actions within a revealed prefix must agree. Once all usable letters
// are public, any reachable route in that world is a valid completion.
function groups(items,fn){
  const out=new Map()
  for(const v of items){
    const id=fn(v)
    if(!out.has(id))out.set(id,[])
    out.get(id).push(v)
  }
  return out
}
export function plan(problem,{delay=0,force=0,oracle=false,first=null}={}){
  const {list,bag,u}=problem
  let rows=list.flatMap(({indices},i)=>indices.map(j=>({i,j})))
  const action=(v,t)=>list[v.i].steps[t]?.join('/')
  if(first!==null)rows=rows.filter(v=>action(v,0)===first)
  function solve(t,rows){
    const visible=t<force?0:Math.max(0,t-delay)
    if(oracle||visible>=u||t>=problem.L)return [...groups(rows,v=>v.j).values()].map(v=>v[0])
    const best=[]
    for(const block of groups(rows,v=>bag[v.j].slice(0,visible)).values()){
      let opt=[]
      for(const q of groups(block,v=>action(v,t)).values()){
        const result=solve(t+1,q)
        if(result.length>opt.length)opt=result
      }
      best.push(...opt)
    }
    return best
  }
  return solve(0,rows).sort((a,b)=>a.j-b.j)
}
export function summary(p){
  const moves=[...new Set(p.list.map(r=>r.steps[0].join('/')))]
  const best=plan(p),free=plan(p,{oracle:true})
  return {stats:p.stats,worlds:p.bag.length,routes:p.list.length,reachable:free.length,
          legal:best.length,common:[1,2,3,4,5,6].map(force=>plan(p,{force}).length),
          delay:Array.from({length:7},(_,delay)=>plan(p,{delay}).length),
          single:Math.max(0,...p.list.map(x=>x.indices.length)),
          first:moves.map(first=>[first,plan(p,{first}).length,plan(p,{first,oracle:true}).length])}
}

// Full visible cap. Never takes a seed, hidden hole or the actual later queue.
import assert from 'node:assert/strict'
import {matrix,lock,normalize} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const code=(f,y)=>types.indexOf(f.p)*4096+f.r*512+f.x*32+y+1
export const decode=i=>[i>>12,(i>>9)&3,(i>>5)&15,(i&31)-1]
export function perms(s){
  return s?[...s].flatMap(p=>perms(s.replace(p,'')).map(w=>p+w)):['']
}
const groups=new Map()
export function world(pool,reduce){
  const key=pool+reduce
  if(groups.has(key))return groups.get(key)
  const words=perms(pool),full=2**words.length-1,m=pool.length
  assert(m>=2&&m<=4)
  const obs=[]
  for(let t=0;t<m;t++){
    const row=new Map()
    for(const [j,w]of words.entries()){
      const p=w.slice(0,t)
      row.set(p,(row.get(p)||0)|(1<<j))
    }
    obs.push([...row.values()])
  }
  const first=Object.fromEntries([...types].map(p=>[p,pool.includes(p)?obs[1][pool.indexOf(p)]:full]))
  // Terminal Hold and played multiset determine each other.
  function node(states,t){
    const mask=states.reduce((v,[j])=>v|(1<<j),0)
    if(t===m){
      const h=states[0][1]
      assert(states.every(([,r])=>r===h))
      return {mask,h}
    }
    const by=new Map()
    for(const [j,r]of states){
      const c=words[j][t]
      function add(p,left){
        if(!by.has(p))by.set(p,[])
        by.get(p).push([j,left])
      }
      if(!reduce){
        add(c,r)
        if(c!==r)add(r,c)
      }else{
        // For a fixed in-pool Hold, retain only its first-position tests.
        // To keep an outside reserve, always play the source.
        if(t===0){
          add(r,c)
          if(!pool.includes(r))add(c,r)
        }else add(c,r)
      }
    }
    return {mask,children:[...by].map(([p,a])=>[p,node(a,t+1)])}
  }
  const root=Object.fromEntries([...types].map(r=>[r,node(words.map((_,i)=>[i,r]),0)]))
  const z={m,words,full,obs,first,root}
  groups.set(key,z)
  return z
}

// Each leaf witnesses a subset of words. When the final missing letter
// is deducible, placements may be chosen separately in each remaining word.
export function supports(rows,z,need=z.full,n=0) {
  if(!need)return true
  if(!rows.length)return false
  if((rows.reduce((m,r)=>m|r.mask,0)&need)!==need)return false
  if(n>=z.m-1||rows.some(r=>(r.mask&need)===need))return true
  const by=new Map()
  for(const r of rows)if(r.mask&need){
    const a=r.path[n]
    if(!by.has(a))by.set(a,[])
    by.get(a).push(r)
  }
  for(const mask of z.obs[n]){
    const block=mask&need
    if(block&&![...by.values()].some(c=>supports(c,z,block,n+1)))return false
  }
  return true
}
export function group(rows,key){
  const table=new Map()
  for(const v of rows){
    const k=key(v)
    if(!table.has(k))table.set(k,[])
    table.get(k).push(v)
  }
  return table
}
export function query(o,reduce=false){
  const {a:A,g:G,q,H,r:R,rem,pool}=matrix(o)
  const z=world(pool,reduce),L=6+z.m,D=L-2
  assert(H.length>D&&o.hold)
  const path=[],hits=[],memo=new Map(),ready=new Map()
  let nodes=0,checks=0
  function cost(a,g,h,f,y){
    if(open(a,g,f,y))return 12 // conservative bound for rotation, shift and HD
    const key=[g,h,code(f,y),...a].join()
    if(memo.has(key))return memo.get(key)
    checks++
    const v=distance(a,g,h,f,y,false)
    memo.set(key,v)
    return v
  }
  function win(a,g,{h:r,mask}){
    if(g+a.length>16&&![...types].every(p=>spawn(a,g,H[D],p)))return
    for(let t=0;t<L;t++){
      const s=path[t]
      if(s.ok===undefined){
        const {a,g,h,f,y}=s
        const len=cost(a,g,h,f,y)
        // Reserve a Hold input and require every possible Current to
        // spawn across the unknown tail. Prefix swaps are already known.
        s.ok=spawn(a,g,h,f.p)&&len+(t<6?Number(q[t]!==f.p):1)<=40&&
          (t<6?spawn(a,g,h,q[t]):g+a.length<=16||[...pool].every(p=>spawn(a,g,h,p)))
      }
      if(!s.ok)return
    }
    const end=[r,g,...a].join()
    if(!ready.has(end)){
      const h=H[D]
      ready.set(end,digs[r][h].some(f=>lock(a,g,h,f,-1,rem-D)&&cost(a,g,h,f,-1)<=39))
    }
    hits.push({end,r,mask,clean:ready.get(end),path:path.map(v=>code(v.f,v.y))})
  }
  function dfs(a,g,t,d,r,stock){
    nodes++
    if(t===L){assert(d===D);win(a,g,stock);return}
    const h=H[d],spare=2+d-t
    if(t===6)stock=z.root[r]
    const cur=q[t]
    const choices=t<6?(cur===r?[[cur,null]]:[[cur,null],[r,null]]):stock.children
    // A blocked first row must disappear before the next dig.
    const blocked=d<D&&(a[0]>>h&1)
    if(!spare&&blocked)return
    for(const [p,next]of choices){
      for(let y=d===D?0:-1;y<=(spare?a.length:-1);y++){
        if(y>0&&spare===1&&blocked)break
        for(const f of y<0?digs[p][h]:forms[p]){
          if(y===0&&spare===1&&blocked&&(a[0]|f.rows[0])!==1023)continue
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          path.push({a,g,h,f,y})
          dfs(b[0],b[1],t+1,d+Number(y<0),p===cur?r:cur,next)
          path.pop()
        }
      }
    }
  }
  dfs(A,G,0,0,R,null)
  return {hits,z,nodes,checks,pool}
}

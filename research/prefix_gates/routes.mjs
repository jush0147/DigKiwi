// Public-state enumerator. Occupied Hold, four distinct tail sources.
// Geometry and input rules match #421. No caller-provided continuation.
import assert from 'node:assert/strict'
import {matrix,lock} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
import {world,decode} from '../hold_order/search.mjs'
export {decode,types}
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const code=(f,y)=>types.indexOf(f.p)*4096+f.r*512+f.x*32+y+1
const stockCache=new Map()

// The same output trie is used for both solvers. Annotate each
// subtree with its possible final Holds. A node above the first r
// has a forced source prefix u, equal to its played word so far.
const target=h=>1<<types.indexOf(h)
function stocks(pool,z){
  if(stockCache.has(pool))return stockCache.get(pool)
  function trim(node,r,play){
    const k=play.indexOf(r)+1
    if(node.h){
      if(!pool.includes(node.h))return null
      assert(k)
      return {k,h:node.h,mask:node.mask,tag:target(node.h)}
    }
    const children=[]
    let tag=0
    for(const [p,child]of node.children){
      const t=trim(child,r,play+p)
      if(t){children.push([p,t]);tag|=t.tag}
    }
    return tag?{tag,children,u:k?null:play}:null
  }
  const root=Object.fromEntries([...types].map(r=>[r,trim(z.root[r],r,'')]))
  stockCache.set(pool,root)
  return root
}

export function engine(o){
  const {a:A,g:G,q,H,r:R,rem,pool}=matrix(o)
  assert(pool.length===4&&H.length>=9&&o.hold)
  const z=world(pool,false),root=stocks(pool,z)
  // A known O always costs one preparation. The tail contains one
  // copy of the final Hold, so the prefix and its reserve are due in full.
  const owe=q.map((_,i)=>q.slice(i).filter(p=>p==='O').length)
  const path=[],cache=new Map(),bonus=new Map()
  let frontier=[]
  const rows=Object.fromEntries([...pool].map(h=>[h,[]]))
  const stats={nodes:0,tail:0,visits:0,checks:0,bonus:0,paths:0,pending:0}
  function cost(a,g,h,f,y){
    if(open(a,g,f,y))return 12
    const id=[g,h,code(f,y),...a].join()
    if(cache.has(id))return cache.get(id)
    stats.checks++
    const v=distance(a,g,h,f,y,false)
    cache.set(id,v)
    return v
  }
  // Compute the seven possible dig actions once per (cap,height,Hold).
  function extra(row){
    if(row.extra)return row.extra
    const {a,g,h}=row,id=[h,g,...a].join()
    if(!bonus.has(id)){
      stats.bonus++
      const swap=digs[h][H[8]].find(f=>lock(a,g,H[8],f,-1,rem-8)&&cost(a,g,H[8],f,-1)<=39)
      if(swap)bonus.set(id,Array(7).fill(code(swap,-1)))
      else bonus.set(id,[...types].map(p=>{
        const f=digs[p][H[8]].find(f=>lock(a,g,H[8],f,-1,rem-8)&&cost(a,g,H[8],f,-1)<=40)
        return f?code(f,-1):0
      }))
    }
    return row.extra=bonus.get(id)
  }
  function win(a,g,{k,h,mask}){
    if(g+a.length>16&&![...types].every(p=>spawn(a,g,H[8],p)))return
    for(let t=0;t<10;t++){
      const s=path[t]
      if(s.ok===undefined){
        const {a,g,h,f,y}=s
        s.ok=spawn(a,g,h,f.p)&&cost(a,g,h,f,y)+(t<6?Number(q[t]!==f.p):1)<=40&&
          (t<6?spawn(a,g,h,q[t]):g+a.length<=16||[...pool].every(p=>spawn(a,g,h,p)))
      }
      if(!s.ok)return
    }
    stats.paths++
    rows[h].push({k,h,a,g,mask,path:path.map(s=>s.key)})
  }
  // With delay enabled, process the child playing r now. Defer the
  // siblings at this exact position until their shared prefix is priced.
  function walk(a,g,t,d,r,tree,allowed,delay){
    stats.nodes++
    if(t>=6)stats.tail++
    if(t===10){assert.equal(d,8);win(a,g,tree);return}
    const h=H[d],spare=2+d-t
    const blocked=d<8&&(a[0]>>h&1)
    if(!spare&&blocked)return
    if(t<6&&spare<owe[t]+Number(r==='O'))return
    if(t===6)tree=root[r]
    const cur=q[t]
    const choices=t<6?(cur===r?[[cur,null]]:[[cur,null],[r,null]]):tree.children
    const waiting=delay&&t>=6&&tree.u!==null&&t<9
    if(waiting)frontier.push({a,g,d,r,tree,allowed,p:path.slice()})
    for(const [p,next]of choices){
      if(waiting&&p!==r)continue
      if(next&&!(next.tag&allowed))continue
      extend(a,g,t,d,t<6&&p!==cur?cur:r,p,next,allowed,delay)
    }
  }
  function extend(a,g,t,d,r,p,next,allowed,delay){
    const h=H[d],spare=2+d-t
    const blocked=d<8&&(a[0]>>h&1)
    for(let y=d===8?0:-1;y<=(spare?a.length:-1);y++){
      if(y>0&&spare===1&&blocked)break
      for(const f of y<0?digs[p][h]:forms[p]){
        if(y===0&&spare===1&&blocked&&(a[0]|f.rows[0])!==1023)continue
        const b=lock(a,g,h,f,y,rem-d)
        if(!b)continue
        path.push({a,g,h,f,y,key:code(f,y)})
        walk(b[0],b[1],t+1,d+Number(y<0),r,next,allowed,delay)
        path.pop()
      }
    }
  }
  function start(layered){
    walk(A,G,0,0,R,null,-1,layered)
    stats.pending=frontier.length
  }
  function more(stage,gate){
    assert(stage>=2&&stage<=4)
    const checkpoints=frontier
    frontier=[]
    if(gate.size)for(const {a,g,d,r,tree,allowed,p} of checkpoints){
      stats.visits++
      const open=gate.get(prefix(p[0].key,p[1].key,p[2].key,stage-1))
      if(!open)continue
      for(const [piece,next]of tree.children){
        if(piece===r)continue
        const tag=allowed&next.tag&open.get(tree.u+piece)
        if(!tag)continue
        path.push(...p)
        extend(a,g,p.length,d,r,piece,next,tag,true)
        path.length=0
      }
    }
    stats.pending=frontier.length
  }
  return {pool,z,target,extra,rows,stats,start,more}
}
// Placement codes fit in 15 bits, so keys of length three are exact.
export function prefix(a,b,c,n){return n===1?a:n===2?a*32768+b:(a*32768+b)*32768+c}

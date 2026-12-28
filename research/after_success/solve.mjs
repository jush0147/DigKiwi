// Complete discrete legal search under a one-preparation budget.
import assert from 'node:assert/strict'
import {spawn,place,open,distance} from '../first_split/engine.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {solver} from '../physical_sharing/reverse.mjs'
import {count} from '../one_more_dig/matrix.mjs'

const columns=Array.from({length:10},(_,i)=>i)
const dig=Object.fromEntries([...types].map(p=>[p,columns.map(h=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const code=(f,y)=>[types.indexOf(f.p),f.r,f.x,y].join('/')
export function words(o){
  function draw(pool,k){
    if(!k)return ['']
    return [...pool].flatMap(x=>draw(pool.replace(x,'')||types,k-1).map(s=>x+s))
  }
  return draw(o.last,o.g-3)
}
export function grouped({menu,arms}){
  const keys=Object.keys(menu),groups={}
  const max=Math.max(...keys.map(k=>count[menu[k][0]]))
  for(const k of keys){
    const [x,s,,u]=menu[k]
    if(count[x]!==max||s!==u||!s)continue
    // Full individual union can be covered by one policy. These
    // families have a single maximal set. Check every bit, not size.
    const union=arms[k].table.map(m=>{
      const a=[]
      for(const b of m.values())for(const v of b.byPrefix.values())for(const [j,r] of v.entries())a[j]|=r
      return a.some(Boolean)?a:[]
    })
    const id=JSON.stringify([x,union])
    ;(groups[id]??=[]).push(k)
  }
  return Object.values(groups).filter(v=>v.length>1)
}

export function explore(o,keys,{forward=false,mode='exact'}={}){
  const G=o.g,H=[...o.h].map(Number),W=words(o),R=columns.filter(x=>x!==H.at(-1))
  const unit=W.length*81,B=unit+1
  const {query}=solver({reuse:0})
  const stats={nodes:0,motion:0,goals:0,ends:0}
  function physical(a,g,h,f,y,swap){
    if(!forward&&open(a,g,f,y))return true
    stats.motion++
    const n=forward?distance(a,g,h,f,y,false):query(a,g,h,f,y)
    return n+Number(swap)<=40
  }
  function moves(a,g,h,cur,held,prepare,fn){
    if(!spawn(a,g,h,cur))return
    // A blocked bottom row has to be completed by the only preparation.
    const block=a[0]>>h&1
    if(block&&(!prepare||count[a[0]]<6))return
    for(const p of cur===held?[cur]:[cur,held]){
      if(p!==cur&&!spawn(a,g,h,p))continue
      const saved=p===cur?held:cur
      for(let y=block?0:-1;y<=(prepare?(block?0:a.length):-1);y++){
        for(const f of y<0?dig[p][h]:forms[p]){
          if(block&&(a[0]^f.rows[0])!==1023)continue
          const b=place(a,g,h,f,y)
          if(b&&fn(...b,saved,f,y,()=>physical(a,g,h,f,y,p!==cur)))return true
        }
      }
    }
  }
  const lastMemo=new Map()
  function last(a,g,held,q,s){
    const k=[g,held,q,s,...a].join('.')
    if(lastMemo.has(k))return lastMemo.get(k)
    const ok=!!moves(a,g,s,q[0],held,q.length>1,(b,n,u,f,y,test)=>
      (y<0||last(b,n,u,q.slice(1),s))&&
      (mode==='static'||(mode==='straight'?open(a,g,f,y):test())))
    lastMemo.set(k,ok)
    return ok
  }
  const exitMemo=new Map()
  function exits(a,g,held,q,r){
    const k=[g,held,q,r,...a].join('.')
    if(exitMemo.has(k))return exitMemo.get(k)
    const ends=new Map()
    exitMemo.set(k,ends)
    function cross(a,g,held,q){
      moves(a,g,r,q[0],held,q.length===3,(b,n,u,f,y,test)=>{
        if(!test())return
        if(y>=0)return cross(b,n,u,q.slice(1))
        const id=[q.length-1,n,u,...b].join('.')
        if(ends.has(id))return
        stats.ends++
        let mask=0
        for(const s of columns)if(s!==r&&last(b,n,u,q.slice(1),s))mask|=1<<s
        ends.set(id,mask)
      })
    }
    cross(a,g,held,q)
    return ends
  }
  function node(t,g,d){return {t,seen:Math.min(2,g-G+d),children:new Map()}}
  const root=node(0,G,0)
  function build(p,a,g,d,t,held,x){
    stats.nodes++
    if(d===G){
      assert(p.seen===2&&t>=W[0].length)
      stats.goals++
      p.leaf={a,g,held,x}
      return
    }
    for(const cur of t===6?o.last:[o.ready[t]]){
      moves(a,g,H[d],cur,held,t===d,(b,n,u,f,y,test)=>{
        const k=code(f,y)
        if(!t&&!keys.includes(k))return
        if(!test())return
        const dd=d+Number(y<0)
        const child=node(t+1,n,dd)
        build(child,b,n,dd,t+1,u,t===6?cur:x)
        if(!child.leaf&&!child.children.size)return
        // The 7th source is already known. Equal landing codes from
        // distinct X histories stay separate if their Hold differs.
        p.children.set(t===6?cur+'@'+k:k,child)
      })
    }
  }
  build(root,o.a,G,0,0,o.held,null)

  // Public observation blocks. Sum worlds separated by a reveal.
  // Until the reveal maximize over their common next placement.
  const blockCache=new Map()
  function blocks({t,seen}){
    const k=t*3+seen
    if(!blockCache.has(k)){
      const idx=[]
      for(const [j,w]of W.entries())for(const r of R)for(const s of columns)if(s!==r){
        idx[100*j+r*10+s]=w.slice(0,t)+'/'+(seen?r:'')+(seen===2?s:'')
      }
      blockCache.set(k,idx)
    }
    return blockCache.get(k)
  }
  function value(tree){
    const endsets=new Map(),reachable=new Set(),second=new Set()
    function solve(p,parent){
      const to=blocks(parent),result=new Map()
      function add(id,m,v){
        const pair=result.get(id)
        if(pair){pair[0]+=m;pair[1]+=v}
        else result.set(id,[m,v])
      }
      if(p.leaf){
        const {a,g,held,x}=p.leaf
        for(const [j,w]of W.entries()){
          if(x&&w[0]!==x)continue
          for(const r of R){
            const ends=exits(a,g,held,(o.ready+w).slice(p.t),r)
            if(!ends.size)continue
            const base=j*100+10*r
            if(!endsets.has(base))endsets.set(base,new Map())
            const dest=endsets.get(base)
            let mask=0
            for(const [id,v] of ends){dest.set(id,v);mask|=v}
            for(const s of columns)if(s!==r){
              const ix=base+s,v=mask>>s&1
              reachable.add(ix)
              if(v)second.add(ix)
              add(to[ix],B+v,v)
            }
          }
        }
      }else{
        const best=new Map()
        for(const child of p.children.values())for(const [id,[m,v]]of solve(child,p)){
          const old=best.get(id)
          if(!old)best.set(id,[m,v])
          else {old[0]=Math.max(old[0],m);old[1]=Math.max(old[1],v)}
        }
        const own=blocks(p)
        const translate=new Map()
        for(let j=0;j<own.length;j++)if(own[j]!==undefined)translate.set(own[j],to[j])
        for(const [id,[m,v]]of best)add(translate.get(id),m,v)
      }
      return result
    }
    const [both,free]=solve(tree,root).get('/')||[0,0]
    const first=Math.floor(both/B),keep=both%B
    assert(first===reachable.size&&keep<=free&&free<=second.size&&free<=first)
    return {first,keep,free,upper:second.size,endsets,second}
  }
  const table={}
  for(const key of keys)table[key]=value(root.children.get(key))
  return {unit,stats,table,W}
}

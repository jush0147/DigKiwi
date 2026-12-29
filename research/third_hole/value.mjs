// Tail movement and preparation helpers adapted from #314 compile.mjs.
import assert from 'node:assert/strict'
import {spawn,place,open} from '../first_split/engine.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {solver} from '../physical_sharing/reverse.mjs'
import {words} from '../after_success/solve.mjs'

const cols=[...'0123456789'].map(Number)
const ways={},digs={}
for(const p of types){
  ways[p]=forms[p].filter(f=>count[f.rows[0]]===1)
  digs[p]=cols.map(h=>ways[p].filter(f=>f.rows[0]===1<<h))
}
const offered=(q,u)=>q===u?[q]:[q,u]
const bit=1024

function tail(stats){
  const {query}=solver({reuse:0})
  function ok(a,g,h,f,y,swap){
    if(open(a,g,f,y))return true
    stats.tests++
    return query(a,g,h,f,y)+Number(swap)<=40
  }
  // Cache the set of top holes reachable by a particular piece.
  // Reuse across roles, piece histories and bottom garbage columns.
  const maskCache=new Map()
  function immediate(a,g,p){
    const id=[p,g,...a].join('.')
    if(maskCache.has(id))return maskCache.get(id)
    let cur=0,swap=0
    if(spawn(a,g,0,p))for(const f of ways[p]){
      const b=f.rows[0],h=31-Math.clz32(b)
      if((swap&b)||!place(a,g,h,f,-1))continue
      let n=1
      if(!open(a,g,f,-1)){
        stats.tests++
        n=query(a,g,h,f,-1)
      }
      if(n<=40)cur|=b
      if(n<=39)swap|=b
    }
    const ans={cur,swap}
    maskCache.set(id,ans)
    return ans
  }
  function direct(a,g,u,c){
    if(!spawn(a,g,0,c))return 0
    return immediate(a,g,c).cur|immediate(a,g,u).swap
  }
  // Try every legal preparation before a dig. The hypothetical hole
  // can affect support and movement even for a pure preparation.
  function prepare(a,g,h,u,c,accept){
    const block=a[0]>>h&1
    if(block&&count[a[0]]<6)return
    for(const p of offered(c,u)){
      if(!spawn(a,g,h,p))continue
      const saved=p===c?u:c
      for(let y=0;y<=(block?0:a.length);y++)for(const f of forms[p]){
        if(block&&(a[0]^f.rows[0])!==1023)continue
        const b=place(a,g,h,f,y)
        if(!b)continue
        stats.prep++
        if(accept(b[0],b[1],saved,()=>ok(a,g,h,f,y,p!==c)))return
      }
    }
  }
  function last(a,g,u,q,skip){
    let ans=direct(a,g,u,q[0])
    if(q.length===2&&spawn(a,g,0,q[0])){
      for(const h of cols)if(h!==skip&&!(ans>>h&1)){
        prepare(a,g,h,u,q[0],(b,m,v,legal)=>{
          if(!(direct(b,m,v,q[1])>>h&1)||!legal())return false
          ans|=1<<h
          return true
        })
      }
    }
    return ans&~(1<<skip)
  }

  // A suffix starting at the next hole. Enumerate every exit state
  // by a dig on this lock or by a preparation followed by a dig.
  function through(a,g,u,q,h,spare,cb){
    function dig(a,g,u,q,check){
      if((a[0]>>h&1)||!spawn(a,g,h,q[0]))return
      for(const p of offered(q[0],u)){
        if(!spawn(a,g,h,p))continue
        for(const f of digs[p][h]){
          const b=place(a,g,h,f,-1)
          if(!b||!ok(a,g,h,f,-1,p!==q[0])||(check&&!check()))continue
          cb(...b,p===q[0]?u:q[0],q.slice(1))
        }
      }
    }
    dig(a,g,u,q)
    if(spare&&spawn(a,g,h,q[0])){
      prepare(a,g,h,u,q[0],(b,m,v,legal)=>dig(b,m,v,q.slice(1),legal))
    }
  }
  const memo=new Map()
  function second(a,g,u,q,s){
    const id=[g,u,q,s,...a].join('.')
    if(memo.has(id))return memo.get(id)
    let score=0
    through(a,g,u,q,s,q.length===3,(b,m,v,w)=>{
      score|=bit|last(b,m,v,w,s)
    })
    memo.set(id,score)
    return score
  }
  return function extend(a,g,u,q,r,sMask){
    const row=new Uint16Array(10)
    through(a,g,u,q,r,q.length===4,(b,m,v,w)=>{
      for(let x=sMask;x;x&=x-1){
        const s=31-Math.clz32(x&-x)
        row[s]|=second(b,m,v,w,s)
      }
    })
    return row
  }
}

function add(m,id,b,v){
  const p=m.get(id)
  if(p){p[0]+=b;p[1]+=v}
  else m.set(id,[b,v])
}
function step(a,g,u,d,o,node){
  let k=node.move,cur=o.ready[node.t-1]
  if(node.t===7){cur=k[0];k=k.slice(2)}
  const [id,r,x,y]=k.split('/').map(Number),p=types[id]
  const f=forms[p].find(f=>f.r===r&&f.x===x)
  assert(p===cur||p===u)
  const b=place(a,g,+o.h[d],f,y)
  return [...b,p===cur?u:cur,d+(y<0)]
}

// Re-use the two-hole prefixes, re-evaluate every winning leaf under
// all possible additional pieces and columns. No hidden observations.
export function evaluate(o,rep,{trace=null}={}){
  const W=words({...o,g:o.g+1})
  const extra=W.length/rep.W.length
  const stats={tests:0,prep:0,rows:0,leaves:0}
  const extend=tail(stats),unit=W.length*729,base=unit+1
  const spans=[]
  for(let j=0;j<=W[0].length;j++)spans[j]=W.filter(w=>w.startsWith(W[0].slice(0,j))).length
  const output={}
  if(!rep.tree)return {output,unit,stats}
  const bits=1023
  // A label is the first word index with this public prefix plus the
  // first known columns. Refinement is monotone along each path.
  function group(t,g,d){
    const seen=Math.min(3,g+d-o.g),step=spans[t]||1
    if(step===1&&seen===3)return null
    const stride=1000*step,mult=10**(3-seen)
    return {seen,id:v=>v-v%stride+v%1000-v%mult}
  }
  function packed(n,a,g,u){
    const map=new Map()
    stats.leaves++
    for(let j=0;j<n.mask.length;j++){
      const sMask=n.mask[j]&bits
      if(!sMask)continue
      const r=j%10,start=Math.floor(j/10)*extra
      for(let i=start;i<start+extra;i++){
        const q=(o.ready+W[i]).slice(n.t)
        assert(q.length===3||q.length===4)
        const row=extend(a,g,u,q,r,sMask)
        for(let m=sMask;m;m&=m-1){
          const s=31-Math.clz32(m&-m)
          assert(row[s]&bit)
          map.set(i*100+10*r+s,row[s]&bits)
          stats.rows++
        }
      }
    }
    return map
  }
  function unpack(m,parent){
    const a=new Map()
    for(const [j,v]of m){
      const id=parent.id(10*j)
      if(parent.seen===3){
        for(const t of cols)if(t!==j%10){
          const b=v>>t&1
          add(a,id+t,base+b,b)
        }
      }else add(a,id,base*9+count[v],count[v])
    }
    return a
  }
  function visit(n,a,g,u,d,parent,path){
    const own=group(n.t,g,d)
    if(!own){
      let m
      if(!n.children)m=packed(n,a,g,u)
      else{
        m=new Map()
        for(const c of n.children)if(c.mask.some(b=>b&bits))
          for(const [j,x]of visit(c,...step(a,g,u,d,o,c),null,null))m.set(j,(m.get(j)||0)|x)
      }
      if(trace&&parent)trace.push({path,words:[...m]})
      return parent?unpack(m,parent):m
    }
    assert(n.children&&parent)
    const best=new Map()
    for(const c of n.children)if(c.mask.some(b=>b&bits)){
      const v=visit(c,...step(a,g,u,d,o,c),own,trace?path.concat(c.move):null)
      for(const [id,[a,b]]of v){
        const prev=best.get(id)
        if(!prev)best.set(id,[a,b])
        else {prev[0]=Math.max(prev[0],a);prev[1]=Math.max(prev[1],b)}
      }
    }
    const result=new Map()
    for(const [id,[x,y]]of best)add(result,parent.id(id),x,y)
    return result
  }
  const root=group(0,o.g,0)
  for(const c of rep.tree.children)if(c.mask.some(b=>b&bits)){
    const v=visit(c,...step(o.a,o.g,o.held,0,o,c),root,[c.move])
    const [n,free]=v.get(0)
    const keep=n%base,prior=Math.floor(n/base)
    assert(Number.isSafeInteger(n)&&keep<=free&&free<=prior&&prior<=unit)
    output[c.move]={prior,keep,free}
  }
  return {output,unit,stats}
}

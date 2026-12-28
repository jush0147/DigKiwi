// Public one-preparation tree truncated exactly when the last old hole clears.
// A leaf uses one bit for R and ten column bits for possible S at each (word,R).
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
const key=(f,y)=>[types.indexOf(f.p),f.r,f.x,y].join('/')
const bit=1024

export function compile(o,restrict=null){
  const W=words(o),G=o.g,H=[...o.h].map(Number),size=W.length*10
  const allowed=1023^(1<<H.at(-1))
  const stats={nodes:0,leaves:0,old:0,tests:0,prep:0,entry:0}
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

  const tailCache=new Map()
  function cross(a,g,u,q){
    const id=[g,u,q,...a].join('.')
    if(tailCache.has(id))return tailCache.get(id)
    const v=new Uint16Array(10)
    tailCache.set(id,v)
    if(!spawn(a,g,0,q[0]))return v
    // A crossing by some shape must be legal before it earns even
    // a first-goal bit. Arrival on the first move leaves one spare lock.
    function take(a,g,u,q,h){
      if(!spawn(a,g,h,q[0])||(a[0]>>h&1))return 0
      let score=0
      for(const p of offered(q[0],u)){
        if(!spawn(a,g,h,p))continue
        for(const f of digs[p][h]){
          const b=place(a,g,h,f,-1)
          if(!b||!ok(a,g,h,f,-1,p!==q[0]))continue
          stats.entry++
          score|=bit|last(...b,p===q[0]?u:q[0],q.slice(1),h)
        }
      }
      return score
    }
    for(const h of cols)if(allowed>>h&1){
      v[h]=take(a,g,u,q,h)
      if(q.length===3){
        const full=2047^(1<<h)
        if(v[h]===full)continue
        prepare(a,g,h,u,q[0],(b,m,saved,legal)=>{
          if((b[0]>>h&1)||!spawn(b,m,h,q[1]))return false
          const x=take(b,m,saved,q.slice(1),h)
          if((x&~v[h])&&legal())v[h]|=x
          return v[h]===full
        })
      }
    }
    return v
  }

  const todo=[]
  function leaf(a,g,u,t,x){
    stats.old++
    for(const task of todo){
      task.valid??=ok(...task.args)
      if(!task.valid)return null
    }
    let v=null
    for(let j=0;j<W.length;j++){
      if(x&&x!==W[j][0])continue
      const z=cross(a,g,u,(o.ready+W[j]).slice(t))
      for(const r of cols)if(z[r]){
        v??=new Uint16Array(size)
        v[j*10+r]=z[r]
      }
    }
    if(!v)return null
    stats.leaves++
    return {t,seen:2,mask:v}
  }
  function walk(a,g,u,t,d,x){
    stats.nodes++
    if(d===G)return leaf(a,g,u,t,x)
    const h=H[d],block=a[0]>>h&1
    if(block&&(d<t||count[a[0]]<6))return null
    const children=[]
    for(const c of t===6?o.last:[o.ready[t]]){
      if(!spawn(a,g,h,c))continue
      for(const p of offered(c,u)){
        if(!spawn(a,g,h,p))continue
        for(let y=block?0:-1;y<=(t===d?(block?0:a.length):-1);y++){
          for(const f of y<0?digs[p][h]:forms[p]){
            if(block&&(a[0]^f.rows[0])!==1023)continue
            const b=place(a,g,h,f,y)
            if(!b||(!t&&restrict&&!restrict.has(key(f,y))))continue
            todo.push({args:[a,g,h,f,y,p!==c]})
            const child=walk(...b,p===c?u:c,t+1,d+(y===-1),t===6?c:x)
            todo.pop()
            if(todo.some(v=>v.valid===false))return null
            if(child){
              child.move=(t===6?c+'@':'')+key(f,y)
              children.push(child)
            }
          }
        }
      }
    }
    if(!children.length)return null
    let mask=children[0].mask
    if(children.length>1){
      mask=mask.slice()
      for(let j=1;j<children.length;j++){
        const m=children[j].mask
        for(let k=0;k<size;k++)mask[k]|=m[k]
      }
    }
    return {t,seen:Math.min(2,g-G+d),mask,children}
  }
  const tree=walk(o.a,G,o.held,0,0,null)
  return {W,unit:81*W.length,tree,stats}
}

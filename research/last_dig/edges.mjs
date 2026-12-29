// The geometry of a transition is independent of the role of its piece.
// Cache an edge once with both key budgets. A non-dig may have a different
// legality for each possible top hole, even with an identical successor.
import {types,forms} from '../last_source/solver.mjs'
import {place,spawn,open} from '../first_split/engine.mjs'
import {solver} from '../physical_sharing/reverse.mjs'

export const index=p=>types.indexOf(p)
const ALL=1023
const pieces=[...types],masks=pieces.map(p=>forms[p].filter(f=>!(f.rows[0]&(f.rows[0]-1))))
const foot=m=>31-Math.clz32(m)
export function machine(stats,observe=null){
  const {query}=solver({reuse:0})
  const states=new Map()
  Object.assign(stats,{caps:0,preps:0,tests:0,terminals:0,visits:0})
  function state(a,g){
    const id=g+'.'+a.join('.')
    let s=states.get(id)
    if(!s){
      s={a,g,spawn:[],digs:[],preps:[],pairs:[],end:[],open:[],now:[],swap:[],static:[]}
      states.set(id,s)
      stats.caps++
    }
    return s
  }
  function can(s,p){return s.spawn[p]??=spawn(s.a,s.g,0,pieces[p])}
  function length(a,g,h,f,y){
    if(open(a,g,f,y))return 1
    stats.tests++
    return query(a,g,h,f,y)
  }
  function direct(s,p,swap){
    if(s.now[p]===undefined){
      const {a,g}=s
      let free=0,held=0
      if(can(s,p))for(const f of masks[p]){
        const bit=f.rows[0],h=foot(bit)
        if((held&bit)||(a[0]&bit)||!place(a,g,h,f,-1))continue
        const n=length(a,g,h,f,-1)
        if(n<=40)free|=bit
        if(n<=39)held|=bit
      }
      s.now[p]=free
      s.swap[p]=held
    }
    return swap?s.swap[p]:s.now[p]
  }
  function staticMask(s,p){
    if(s.static[p]!==undefined)return s.static[p]
    let ans=0
    for(const f of masks[p]){
      const bit=f.rows[0]
      if((ans&bit)||(s.a[0]&bit))continue
      let ok=true
      for(let i=1;i<f.rows.length;i++)if(s.a[i-1]&f.rows[i]){ok=false;break}
      if(ok)ans|=bit
    }
    s.static[p]=ans
    return ans
  }
  function digs(s,p){
    if(s.digs[p])return s.digs[p]
    const list=s.digs[p]=[],{a,g}=s
    if(can(s,p))for(const f of masks[p]){
      const b=f.rows[0],h=foot(b)
      if(a[0]&b)continue
      const z=place(a,g,h,f,-1)
      if(!z)continue
      const n=length(a,g,h,f,-1)
      if(n<=40)list.push({b,h,n,to:state(...z)})
    }
    return list
  }
  function preps(s,p){
    if(s.preps[p])return s.preps[p]
    const list=s.preps[p]=[],{a,g}=s
    if(!can(s,p))return list
    // Try support over a solid floor. Removing the top-hole cell
    // matters only when it was the sole point of support.
    for(const f of forms[pieces[p]])for(let y=0;y<=a.length;y++){
      const m=f.rows[0],b=foot(m)
      const out=place(a,g,(b+1)%10,f,y)
      if(!out)continue
      let valid=ALL
      if(!y&&!(m&(m-1))&&!place(a,g,b,f,y))valid^=m
      const z=out[0]
      const clear=z.length<Math.max(a.length,y+f.rows.length)
      const straight=open(a,g,f,y)
      list.push({f,y,z,g:out[1],clear,possible:valid&~z[0],done:straight?ALL:0,
                 cur:straight?valid:0,swap:straight?valid:0})
      stats.preps++
    }
    return list
  }
  function legal(s,p,bit,swap){
    if(!(p.possible&bit))return false
    if(!(p.done&bit)){
      p.done|=bit
      stats.tests++
      const n=query(s.a,s.g,foot(bit),p.f,p.y)
      if(n<=40)p.cur|=bit
      if(n<=39)p.swap|=bit
    }
    return !!((swap?p.swap:p.cur)&bit)
  }
  // Every possible dig reached with one non-dig first, for an
  // ordered pair of played pieces. Check the prep only on demand.
  function pairs(s,p,q){
    const id=p*7+q
    if(s.pairs[id])return s.pairs[id]
    const list=s.pairs[id]=[]
    for(const a of preps(s,p)){
      if(!a.possible||!spawn(a.z,a.g,0,pieces[q]))continue
      for(const f of masks[q]){
        const bit=f.rows[0]
        if(!(a.possible&bit))continue
        const h=foot(bit)
        const z=place(a.z,a.g,h,f,-1)
        if(!z||!legal(s,a,bit,false))continue
        const n=length(a.z,a.g,h,f,-1)
        if(n<=40)list.push({b:bit,h,n,a,to:state(...z)})
      }
    }
    return list
  }
  function through(s,u,c,x,spare,emit){
    if(!can(s,c))return
    for(const p of c===u?[c]:[c,u]){
      const saved=p===c?u:c
      for(const d of digs(s,p))if(d.n+(p!==c)<=40)emit(d.h,d.to,saved,1)
      if(!spare)continue
      for(const q of x===saved?[x]:[x,saved]){
        for(const d of pairs(s,p,q)){
          if(d.n+(x!==q)>40||!legal(s,d.a,d.b,p!==c))continue
          if(!spawn(d.a.z,d.a.g,0,pieces[x]))continue
          emit(d.h,d.to,x===q?saved:x,2)
        }
      }
    }
  }
  function immediate(s,u,c){
    if(!can(s,c))return 0
    return direct(s,c,false)|direct(s,u,true)
  }
  // A dig silhouette spans at most 3 columns. Park the current
  // unrotated on a disjoint side of width >= 4. On a low cap, a
  // direct vertical entry of the next piece survives even a clear.
  function parking(s,x){
    if(s.a.length>5)return 0
    if(s.open[x]===undefined){
      let m=0
      for(const f of masks[x])if(open(s.a,s.g,f,-1))m|=f.rows[0]
      s.open[x]=m
    }
    return s.open[x]
  }
  function last(s,u,c,x){
    if(c===-1)return immediate(s,u,x)
    if(!can(s,c))return 0
    const key=(u*7+c)*7+x
    if(s.end[key]!==undefined)return s.end[key]
    stats.terminals++
    let m=immediate(s,u,c)|parking(s,x)
    for(const p of c===u?[c]:[c,u]){
      const saved=p===c?u:c
      const bound=staticMask(s,saved)|staticMask(s,x)
      for(const a of preps(s,p)){
        const need=a.possible&~m&(a.clear?ALL:bound)
        if(!need)continue
        if(!spawn(a.z,a.g,0,pieces[x]))continue
        for(const q of x===saved?[x]:[x,saved]){
          if(q!==x&&!spawn(a.z,a.g,0,pieces[q]))continue
          for(const f of masks[q]){
            const bit=f.rows[0]
            if(!(need&bit)||(m&bit))continue
            const h=foot(bit)
            if(!place(a.z,a.g,h,f,-1)||!legal(s,a,bit,p!==c))continue
            if(length(a.z,a.g,h,f,-1)+(q!==x)<=40)m|=bit
          }
        }
      }
    }
    if(observe)observe(s,u,c,x,m,immediate(s,u,c),direct(s,x,false))
    s.end[key]=m
    return m
  }
  return {state,through,last}
}

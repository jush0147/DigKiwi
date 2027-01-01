// Two hidden digs once all the relevant information has been revealed.
// Caches follow last_dig/edges.mjs with a separate height for each dig count.
import {forms} from '../last_source/solver.mjs'
import {spawn} from '../lifeline/floor.mjs'
import {open} from '../first_split/engine.mjs'
import {lock} from '../exit_control/paths.mjs'
import {thin,offered} from './prefix.mjs'
const col=m=>31-Math.clz32(m)
const ALL=1023
const clear=(a,f,y,b)=>b.length<Math.max(a.length,f.rows.length+y)
function staticMask(a,p){
  let m=0
  next:for(const f of thin[p]){
    const bit=f.rows[0]
    if((m|a[0])&bit)continue
    for(let j=1;j<f.rows.length;j++)if(a[j-1]&f.rows[j])continue next
    m|=bit
  }
  return m
}
export function engine({length,stats,rem,H}){
  const skip=H.at(-1),states=new Map()
  function state(a,g,left){
    const k=[left,g,...a].join()
    if(!states.has(k))states.set(k,{a,g,left,can:{},dig:{},prep:{},st:{},dir:{},last:{},rows:{},shadow:{}})
    return states.get(k)
  }
  function can(s,p){return s.can[p]??=spawn(s.a,s.g,0,p)}
  function fit(s,p){return s.st[p]??=staticMask(s.a,p)}
  function reach(s,p,swap){
    if(!s.dir[p]){
      let free=0,held=0
      const {a,g,left}=s
      if(can(s,p))for(const f of thin[p]){
        const bit=f.rows[0],h=col(bit)
        if((held|a[0])&bit||!lock(a,g,h,f,-1,left))continue
        const n=length(a,g,h,f,-1)
        if(n<=40)free|=bit
        if(n<=39)held|=bit
      }
      s.dir[p]=[free,held]
    }
    return s.dir[p][+swap]
  }
  function direct(s,u,c){
    if(!can(s,c))return 0
    return reach(s,c,false)|(c===u?0:reach(s,u,true))
  }
  function digs(s,p){
    if(s.dig[p])return s.dig[p]
    const out=s.dig[p]=[],{a,g,left}=s
    if(can(s,p))for(const f of thin[p]){
      const h=col(f.rows[0])
      if(h===skip||a[0]>>h&1)continue
      const b=lock(a,g,h,f,-1,left)
      if(!b)continue
      const n=length(a,g,h,f,-1)
      if(n<=40)out.push({h,n,to:state(...b,left-1)})
    }
    return out
  }
  function preparations(s,p){
    if(s.prep[p])return s.prep[p]
    const out=s.prep[p]=[],{a,g,left}=s
    if(!can(s,p))return out
    for(const f of forms[p])for(let y=0;y<=a.length;y++){
      const m=f.rows[0],h=col(m)
      const b=lock(a,g,(h+1)%10,f,y,left)
      if(!b)continue
      let possible=ALL&~b[0][0]
      if(!y&&!(m&(m-1))&&!lock(a,g,h,f,y,left))possible&=~m
      if(!possible)continue
      const straight=open(a,g,f,y)
      const park=straight&&f.r===0&&(f.x===0||f.rows.some(row=>row&512))
      out.push({f,y,a:b[0],g:b[1],clear:clear(a,f,y,b[0]),possible,park,
        done:straight?ALL:0,free:straight?ALL:0,held:straight?ALL:0})
      stats.preps++
    }
    return out
  }
  function legal(s,a,bit,swap){
    if(!(a.done&bit)){
      a.done|=bit
      const n=length(s.a,s.g,col(bit),a.f,a.y)
      if(n<=40)a.free|=bit
      if(n<=39)a.held|=bit
    }
    return !!(bit&(swap?a.held:a.free))
  }
  // One spare lock after R. A disjoint parking move retains the open ray
  // on a low stack. For everything else test the actual landing and kicks.
  function last(s,u,c,x){
    if(!can(s,c))return 0
    const id=u+c+x
    if(s.last[id]!==undefined)return s.last[id]
    let m=direct(s,u,c)
    if(s.a.length<=5)for(const f of thin[x])if(open(s.a,s.g,f,-1))m|=f.rows[0]
    for(const p of offered(c,u)){
      const saved=p===c?u:c
      const bound=fit(s,saved)|fit(s,x)
      for(const a of preparations(s,p)){
        const need=a.possible&~m&(a.clear?ALL:bound)
        if(!need||!spawn(a.a,a.g,0,x))continue
        for(const q of offered(x,saved)){
          if(q!==x&&!spawn(a.a,a.g,0,q))continue
          for(const f of thin[q]){
            const bit=f.rows[0],h=col(bit)
            if(!(bit&need)||bit&m)continue
            if(!lock(a.a,a.g,h,f,-1,s.left)||!legal(s,a,bit,p!==c))continue
            if(length(a.a,a.g,h,f,-1)+Number(q!==x)<=40)m|=bit
          }
        }
      }
    }
    return s.last[id]=m
  }
  // Erase the cells of a prep that did not participate in any clear
  // through R. Ignore motion and support. Retain its slot in the supply.
  function shadow(s,q){
    if(s.shadow[q])return s.shadow[q]
    const list=s.shadow[q]=[]
    next:for(const f of thin[q]){
      const h=col(f.rows[0])
      if(h===skip||s.a[0]>>h&1)continue
      const a=s.a.slice()
      for(let i=1;i<f.rows.length;i++){
        if(a[i-1]&f.rows[i])continue next
        a[i-1]|=f.rows[i]
        if(a[i-1]===ALL)continue next
      }
      list.push({h,a,st:{}})
    }
    return list
  }
  // For free routes the three remaining sources are c,x,y. A spent
  // route uses c,x only. Return one array indexed by R for each metric.
  function row(n,c,x,y,mode){
    const s=state(n.a,n.g,rem),u=n.u
    const id=u+c+x+(y||'')+mode
    if(s.rows[id])return s.rows[id]
    const early=new Uint16Array(10),base=new Uint16Array(10)
    const low=new Uint16Array(10),high=new Uint16Array(10)
    const result=s.rows[id]={early,base,low,high}
    if(!can(s,c))return result
    for(const p of offered(c,u)){
      const saved=p===c?u:c
      for(const d of digs(s,p)){
        if(d.n+Number(p!==c)>40)continue
        const ban=1<<d.h
        if(y){
          early[d.h]|=direct(d.to,saved,x)&~ban
          base[d.h]|=last(d.to,saved,x,y)&~ban
        }else base[d.h]|=direct(d.to,saved,x)&~ban
      }
    }
    low.set(base)
    if(y)for(const p of offered(c,u)){
      const saved=p===c?u:c
      for(const q of offered(x,saved)){
        const v=q===x?saved:x
        if(mode==='bound')for(const z of shadow(s,q)){
          const m=(z.st[y]??=staticMask(z.a,y))|(z.st[v]??=staticMask(z.a,v))
          high[z.h]|=m&~(1<<z.h)
        }
        for(const a of preparations(s,p)){
          if(!spawn(a.a,a.g,0,x)||(q!==x&&!spawn(a.a,a.g,0,q)))continue
          for(const f of thin[q]){
            const bit=f.rows[0],h=col(bit)
            if(h===skip||!(a.possible&bit))continue
            if(mode==='bound'&&!a.clear&&!a.park){
              let exception=false
              for(let i=1;i<f.rows.length;i++)
                if((a.a[i-1]|f.rows[i])===ALL){exception=true;break}
              if(!exception){stats.erased++;continue}
            }
            const b=lock(a.a,a.g,h,f,-1,rem)
            if(!b)continue
            if(mode!=='eager'&&mode!=='eagerFlat'){
              const demand=ALL&~(low[h]|bit)
              if(!demand||!((staticMask(b[0],v)|staticMask(b[0],y))&demand))continue
            }
            stats.checks++
            if(!legal(s,a,bit,p!==c))continue
            if(length(a.a,a.g,h,f,-1)+Number(q!==x)>40)continue
            const m=direct(state(...b,rem-1),v,y)&~bit
            if(a.park&&m&~low[h])stats.parked++
            low[h]|=m
          }
        }
      }
    }
    for(let i=0;i<10;i++)high[i]|=low[i]
    return result
  }
  return row
}

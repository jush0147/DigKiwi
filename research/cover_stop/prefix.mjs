// Adapted from last_dig/cut.mjs. At G digs all relevant signals are public.
// Clamp refill near the end, and keep integer placement keys as in #439.
import {matrix,lock} from '../exit_control/paths.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {open} from '../first_split/engine.mjs'
import {spawn,distance} from '../lifeline/floor.mjs'
import {solver} from '../physical_sharing/reverse.mjs'
import {words} from '../hidden_price/routes.mjs'
const pop=Array.from({length:1024},(_,k)=>k.toString(2).split('1').length-1)
export const offered=(c,u)=>c===u?[c]:[c,u]
export const thin=Object.fromEntries([...types].map(p=>[p,forms[p].filter(f=>pop[f.rows[0]]===1)]))
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,i)=>thin[p].filter(f=>f.rows[0]===1<<i))]))
export function compile(o){
  const {a,g:G,H,q,r,pool,rem}=matrix(o)
  const W=words(pool,G-3)
  const stats={nodes:0,exits:0,spare:0,tests:0,preps:0,checks:0,erased:0,parked:0}
  const {query}=solver({reuse:0})
  function length(a,g,h,f,y){
    if(open(a,g,f,y))return 1
    stats.tests++
    // The negative pivot in the first_split fallback is not representable.
    // Use the shifted queue on the lowest floor when a fallback is possible.
    if(g===3&&a.length+g>18)return distance(a,g,h,f,y,false)
    try{return query(a,g,h,f,y)}
    catch(e){if(e.message!=='pose range')throw e;return distance(a,g,h,f,y,false)}
  }
  const path=[]
  function visit(a,g,u,t,d){
    stats.nodes++
    if(d===G){
      for(const step of path){
        step.ok??=length(...step.args)+step.swap<=40
        if(!step.ok)return
      }
      stats.exits++
      if(t===d)stats.spare++
      return {a,g,u,t,d}
    }
    const h=H[d],c=q[t],blocked=a[0]>>h&1
    if(blocked&&(t>d||pop[a[0]]<6))return
    if(!spawn(a,g,h,c))return
    const children=[]
    for(const p of offered(c,u)){
      if(p!==c&&!spawn(a,g,h,p))continue
      for(let y=blocked?0:-1;y<=(t>d?-1:blocked?0:a.length);y++){
        for(const f of y<0?digs[p][h]:forms[p]){
          if(blocked&&(a[0]^f.rows[0])!==1023)continue
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          path.push({args:[a,g,h,f,y],swap:Number(p!==c)})
          const child=visit(...b,p===c?u:c,t+1,d+Number(y<0))
          path.pop()
          if(path.some(x=>x.ok===false))return
          if(child){
            child.move=4096*types.indexOf(p)+512*f.r+32*f.x+y+1
            children.push(child)
          }
        }
      }
    }
    if(children.length)return {t,d,g,children}
  }
  const tree=visit(a,G,r,0,0)
  return {G,H,q,W,rem:rem-G,stats,tree,length}
}

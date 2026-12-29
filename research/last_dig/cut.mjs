// Full old routes adapted from #314. No need to price R or S first.
import {spawn,place,open} from '../first_split/engine.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {solver} from '../physical_sharing/reverse.mjs'
import {words} from '../after_success/solve.mjs'
const digs={}
for(const p of types)digs[p]=Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))
const offered=(q,u)=>q===u?[q]:[q,u]
const key=(f,y)=>[types.indexOf(f.p),f.r,f.x,y].join('/')

export function compile(o){
  const W=words(o),G=o.g,H=[...o.h].map(Number)
  const stats={nodes:0,leaves:0,old:0,tests:0}
  const {query}=solver({reuse:0})
  function ok(a,g,h,f,y,swap){
    if(open(a,g,f,y))return true
    stats.tests++
    return query(a,g,h,f,y)+Number(swap)<=40
  }
  const todo=[]
  function leaf(a,g,u,t,x){
    stats.old++
    for(const task of todo){
      task.valid??=ok(...task.args)
      if(!task.valid)return null
    }
    stats.leaves++
    return {t,a,g,u,d:G,x}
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
            if(!b)continue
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
    return {t,g,d,children}
  }
  const tree=walk(o.a,G,o.held,0,0,null)
  return {W,tree,stats}
}

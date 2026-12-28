// A second calculation for board 21. Hand drawings, no transpositions,
// no vacancy bounds, height ceiling or mobility pruning of the geometry.
import assert from 'node:assert/strict'
import {drawings,access} from '../last_source/geometry.mjs'

export const A='T/-1/128/448', B='T/-1/128/192/128'
export function paths(v,u,receive){
  const {cap,hold,h,q}=v
  assert(v.mask===127&&h.length===9)
  const trace=[],checks=new Map()
  const counter={visits:0,checks:0,geometric:Array(10).fill(0),upper:Array(10).fill(0)}
  function possible(){
    for(const [a,x,p,y,shape] of trace){
      const key=[x,p,y,...shape,'|',...a].join('/')
      if(!checks.has(key)){
        checks.set(key,access(a,x,p,y,shape))
        counter.checks++
      }
      if(!checks.get(key))return false
    }
    return true
  }
  function visit(a,d,saved,word){
    counter.visits++
    const t=trace.length,left=2-t+d
    if(t&&trace.at(-1)[3]===-1&&d>=4){
      counter.geometric[d]++
      if(possible()){
        counter.upper[d]++
        receive(d,word,trace.map(([, ,p,y,s])=>[p,y,...s].join('/')))
      }
    }
    if(d===9)return
    const x=+h[d],floor=1023^(1<<x)
    const sources=t<6?[(q+u)[t]]:[...'IOTSZJL'].filter(p=>!word.includes(p))
    for(const cur of sources)for(const p of new Set([cur,saved]))
    for(const shape of drawings[p])for(let y=-1;y<=(left?a.length:-1);y++){
      if(y<0&&shape[0]!==1<<x)continue
      let hit=false,rest=y<0
      const b=a.slice()
      for(const [j,m] of shape.entries()){
        const i=y+j
        if(i<0)continue
        if(a[i]&m){ hit=true;break }
        if((i===0?floor:a[i-1])&m)rest=true
        b[i]|=m
      }
      if(hit||!rest)continue
      trace.push([a,x,p,y,shape])
      visit(b.filter(r=>r!==1023),d+Number(y<0),p===cur?saved:cur,t<6?word:word+cur)
      trace.pop()
    }
  }
  visit(cap,0,hold,u)
  return counter
}

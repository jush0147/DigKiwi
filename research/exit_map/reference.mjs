// Direct Bellman check on public observations only. No archived graph,
// path masks, reverse movement or prefix supply compiler.
import assert from 'node:assert/strict'
import {drawings} from '../last_source/geometry.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance,open} from '../first_split/engine.mjs'
const shapes=Object.fromEntries([...types].map(p=>[p,drawings[p].map(r=>{
  const f=forms[p].find(f=>f.rows.join('.')===r.join('.'))
  assert(f)
  return {rows:r,f}
})]))
const pop=Array.from({length:1024},(_,v)=>v.toString(2).replaceAll('0','').length)
export function direct(o,z=null,gravity=false){
  const H=[...o.h].map(Number),remaining=H.length,stock=remaining>=5?[...o.last]:["-"]
  const holes=z===null?Array.from({length:10},(_,h)=>h).filter(h=>h!==H.at(-1)):[z]
  const stats={nodes:0,steps:0,bfs:0}
  const memo=new Map(),access=new Map()
  function* moves(a,g,h,cur,held,free){
    if(!spawn(a,g,h,cur))return
    const floor=1023^(1<<h)
    for(const p of new Set([cur,held])){
      if(p!==cur&&!spawn(a,g,h,p))continue
      for(const {rows,f} of shapes[p]){
        heights:for(let y=-1;y<=(free?a.length:-1);y++){
          if(y<0&&rows[0]!==1<<h)continue
          if(y+g+rows.length>20)continue
          let supported=y<0
          const b=a.slice()
          for(let j=y<0?1:0;j<rows.length;j++){
            const r=y+j
            if(a[r]&rows[j])continue heights
            if((r?a[r-1]:floor)&rows[j])supported=true
            b[r]|=rows[j]
          }
          if(!supported)continue
          const t=b.filter(r=>r!==1023)
          const high=y<0?Math.max(3,g-1):t.length<b.length?g:9
          if(t.length+high>20)continue
          stats.steps++
          const k=[types.indexOf(p),f.r,f.x,y].join('/')
          function ok(){
            if(open(a,g,f,y))return true
            const key=[k,g,h,...a].join('.')
            if(!access.has(key)){
              stats.bfs++
              access.set(key,distance(a,g,h,f,y,gravity))
            }
            const n=access.get(key)
            return Number.isFinite(n)&&(gravity||n+Number(p!==cur)<=40)
          }
          yield {k,ok,s:[t,high,p===cur?held:cur],dig:Number(y<0)}
        }
      }
    }
  }
  function finish(a,g,held,q,h){
    for(const r of moves(a,g,h,q[0],held,q.length>1)){
      if((r.dig||finish(...r.s,q.slice(1),h))&&r.ok())return true
    }
    return false
  }
  // At lock three X and Y are visible. Optimize separately for a
  // known hole, its natural reveal and the two delayed reveals.
  function solve(a,g,held,d,q){
    if(remaining-d>=q.length)return null
    const k=[g,held,d,q,...a].join('.')
    if(memo.has(k))return memo.get(k)
    stats.nodes++
    let old=false,mask=0,legal=0,seven=0,late=0
    if(d===remaining){
      old=true
      for(const h of holes)if(finish(a,g,held,q,h))mask|=1<<h
      late=pop[mask]
    }else{
      if((a[0]>>H[d]&1)&&10-pop[a[0]]>4*(q.length-1-remaining+d))return null
      for(const r of moves(a,g,H[d],q[0],held,q.length-1>remaining-d)){
        const sub=solve(...r.s,d+r.dig,q.slice(1))
        if(!sub||!r.ok())continue
        old=true
        mask|=sub.mask
        legal=Math.max(legal,sub.legal)
        seven=Math.max(seven,sub.seven)
        late=Math.max(late,sub.late)
      }
    }
    if(g>remaining-d)legal=pop[mask]
    if(remaining-d<=2)seven=pop[mask]
    const result=old?{mask,legal,seven,late}:null
    memo.set(k,result)
    return result
  }
  const menu={}
  for(const a of moves(o.a,o.g,H[0],o.ready[0],o.held,true)){
    if(!a.ok())continue
    const visible=a.s[1]>remaining-a.dig
    const seconds=[...moves(...a.s.slice(0,2),H[a.dig],o.ready[1],a.s[2],a.dig===1)]
    let short=0,score=0,delay=0,seven=0,early=0,ifY=0,full=0
    for(const [j,x] of stock.entries()){
      const ys=remaining<6?["-"]:stock.length===1?[...types]:stock.filter(p=>p!==x)
      const wins=ys.map(()=>0),givenY=ys.map(()=>0),givenR=holes.map(()=>0)
      let best=0,bestLate=0,bestSeven=0
      for(const b of seconds){
        const table=ys.map(y=>solve(...b.s,a.dig+b.dig,(o.ready.slice(2)+x+y).slice(0,remaining)))
        if(!table.some(Boolean)||!b.ok())continue
        assert(table.every(Boolean))
        short|=1<<j
        for(const [l,r] of table.entries()){
          wins[l]|=r.mask
          givenY[l]=Math.max(givenY[l],r.legal)
        }
        for(const [l,h] of holes.entries()){
          const v=table.filter(r=>r.mask>>h&1).length
          givenR[l]=Math.max(givenR[l],v)
        }
        best=Math.max(best,table.reduce((n,r)=>n+r.legal,0))
        bestSeven=Math.max(bestSeven,table.reduce((n,r)=>n+r.seven,0))
        bestLate=Math.max(bestLate,table.reduce((n,r)=>n+r.late,0))
      }
      const known=givenR.reduce((n,v)=>n+v,0)
      const upper=wins.reduce((n,v)=>n+pop[v],0)
      score+=visible?known:best
      delay+=bestLate
      seven+=bestSeven
      early+=known
      ifY+=visible?upper:givenY.reduce((n,v)=>n+v,0)
      full+=upper
    }
    if(short)menu[a.k]=[short,score,z===null?delay:null,early,ifY,full,z===null?seven:null]
  }
  return {menu,stats}
}

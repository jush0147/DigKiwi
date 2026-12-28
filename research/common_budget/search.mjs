// One local decision. The last variable source becomes visible after
// the first lock. No actual future is passed to this search.
import {projected} from './project.mjs'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {spawn,place,open} from '../first_split/engine.mjs'
import {solver} from '../physical_sharing/reverse.mjs'

const P=[...types]
const holes=Array.from({length:10},(_,h)=>P.map(p=>forms[p].filter(f=>f.rows[0]===1<<h)))
const runs=count.map((n,m)=>m.toString(2).padStart(10,'0').split('1').reduce((s,r)=>s+Math.ceil(r.length/4),0))
const index=p=>types.indexOf(p)
const bit=p=>1<<p
const tag=(p,f,y)=>[p,f.r,f.x,y].join('/')

function enough(a,h,k){
  let need=0
  for(let i=0;a[i]>>h&1;i++){
    need+=10-count[a[i]]
    if(need>4*k||runs[a[i]]>k)return false
  }
  return true
}

function reserve(H,queue){
  // Optimistically ignore all cap collisions, placement support and motion.
  // 0 impossible, 1 needs the draw for the last dig, 2 can save a digger.
  const memo=new Int8Array(7*8*7)
  function test(i,d,hold){
    if(d===H.length)return 2
    if(i===6)return holes[H[d]][hold].length?2:1
    const id=(i*8+d)*7+hold
    if(memo[id])return memo[id]-1
    const cur=queue[i]
    let value=0
    for(const p of cur===hold?[cur]:[cur,hold]){
      const saved=p===cur?hold:cur
      if(holes[H[d]][p].length)value=Math.max(value,test(i+1,d+1,saved))
      if(7-i>H.length-d)value=Math.max(value,test(i+1,d,saved))
    }
    memo[id]=value+1
    return value
  }
  return test
}
export function search(obs,{method='reserve',limit=Infinity,proof=false,check=false,deadline=Infinity}={}){
  const audit=method==='audit'
  const {a,g,ready,held,last}=obs,H=[...obs.h].map(Number)
  const queue=[...ready].map(index),draws=[...last].map(index)
  assert(queue.length===6&&draws.length&&held&&H.length>=5&&H.length<=7)
  const all=draws.reduce((m,p)=>m|bit(p),0)
  const diggers=draws.reduce((m,p)=>holes[H.at(-1)][p].length?m|bit(p):m,0)
  const oracle=reserve(H,queue)
  const stats={nodes:0,shapes:0,edges:0,walks:0,ends:0,abstract:0,checked:0}
  const timeout=Symbol()
  const tick=deadline===Infinity?null:()=>{if(performance.now()>=deadline)throw timeout}
  const projectedRows={one:1,two:2,three:3,hybrid:3,forced:3}[method]
  const bound=projectedRows||check?projected(H,queue,draws,all,stats,tick):null
  function validate(a,d,i,hold,m){
    if(!check||!m||!i||7-i-H.length+d>1)return
    stats.checked++
    let prev=all
    for(let r=1;r<=3;r++){
      const b=bound(a,i,d,hold,r)
      assert(!(m&~b)&&!(b&~prev))
      prev=b
    }
    const supply=oracle(i,d,hold)
    assert(!(m&~(supply===2?all:supply===1?diggers:0)))
  }
  const {query}=solver({reuse:0})
  const values=Array(7).fill(0),arms={},events=[]
  const witnesses=[],path=[]
  let current=null,best=0,pick=null,stopped=false,rootUpper=all
  const exact=new Map()
  function steps(a,g,h,f,y){
    if(open(a,g,f,y))return 1
    stats.walks++
    return query(a,g,h,f,y)
  }
  function credit(mask,i){
    if(!mask)return
    stats.ends++
    if(proof)witnesses.push({path:path.slice(),mask})
    if(audit)return
    arms[current]|=mask
    const score=count[arms[current]]
    if(score>best){
      pick=current
      best=score
      const event=[stats.nodes,current,arms[current],i,stats.shapes,stats.walks]
      if(tick)event.push(performance.now())
      events.push(event)
    }
  }
  function final(a,g,h,hold){
    let valid=0,win=0
    for(const p of draws)if(spawn(a,g,h,P[p]))valid|=bit(p)
    const moves=[hold,...draws.filter(p=>p!==hold)]
    for(const p of moves){
      if(!spawn(a,g,h,P[p]))continue
      for(const f of holes[h][p]){
        stats.shapes++
        if(!place(a,g,h,f,-1))continue
        stats.edges++
        const n=steps(a,g,h,f,-1)
        if(!isFinite(n)||n>40)continue
        if(p===hold&&n<=39)return valid
        win|=bit(p)
      }
    }
    return win&valid
  }
  function visit(a,g,d,i,hold){
    if(d===H.length){
      credit(all,i)
      if(audit)for(let j=i;j<=6;j++)values[j]=count[all]
      return all
    }
    const x=H[d],left=7-i-H.length+d
    if(!enough(a,x,left))return 0
    let id
    if(audit&&!proof){
      id=[g,d,i,hold,...a].join('/')
      if(exact.has(id))return exact.get(id)
    }
    if(stats.nodes>=limit){stopped=true;return 0}
    if(tick)tick()
    stats.nodes++
    if(i===6){
      const m=final(a,g,x,hold)
      validate(a,d,i,hold,m)
      credit(m,i)
      values[i]=Math.max(values[i],count[m])
      if(id)exact.set(id,m)
      return m
    }
    const cur=queue[i]
    if(!spawn(a,g,x,P[cur]))return 0
    const typesHere=cur===hold?[cur]:[cur,hold]
    const smart=method==='reserve'||!!projectedRows
    const ranked=method==='rank'||smart
    let result=0
    function explore(m){
      const {b,p,saved,digs,f,y,up}=m
      if(!audit&&(!i?count[up]<=best:!(up&~arms[current])))return
      const free=left-Number(y>=0)
      if(projectedRows&&free<=(method==='forced'?0:1)){
        const rows=method==='hybrid'&&free?2:projectedRows
        const mask=up&bound(b[0],i+1,digs,saved,rows)
        if(!i?count[mask]<=best:!(mask&~arms[current]))return
      }
      const n=steps(a,g,x,f,y)
      if(!isFinite(n)||n+Number(p!==cur)>40)return
      const key=(!i||proof)?tag(p,f,y):''
      if(!i){current=key;arms[key]=0}
      if(proof)path.push(key)
      const found=visit(b[0],b[1],digs,i+1,saved)
      if(proof)path.pop()
      if(!i&&audit)arms[key]=found
      result|=found
    }
    // Try dig and preparation families lazily. In reserve mode move
    // known-supply routes ahead of all routes forced to use the last draw.
    const must=left===1&&(a[0]>>x&1)
    const batches=[]
    for(const dig of left?[true,false]:[true]){
      const choices=[]
      for(const p of typesHere){
        if(p!==cur&&!spawn(a,g,x,P[p]))continue
        const saved=p===cur?hold:cur
        const digs=d+Number(dig)
        const r=smart?oracle(i+1,digs,saved):2
        const up=r===2?all:r===1?diggers:0
        if(up)choices.push({p,saved,digs,up,r})
      }
      if(smart){
        for(const r of [2,1])if(choices.some(c=>c.r===r))
          batches.push({dig,choices:choices.filter(c=>c.r===r),r})
      }else batches.push({dig,choices,r:2})
    }
    if(smart)batches.sort((a,b)=>b.r-a.r)
    outer:for(const {dig,choices} of batches){
      const list=[]
      for(const {p,saved,digs,up} of choices){
        if(!audit&&(!i?count[up]<=best:!(up&~arms[current])))continue
        for(let y=dig?-1:0;y<=(dig?-1:must?0:a.length);y++)
        for(const f of dig?holes[x][p]:forms[P[p]]){
          if(must&&y===0&&(a[0]^f.rows[0])!==1023)continue
          stats.shapes++
          const b=place(a,g,x,f,y)
          if(!b)continue
          stats.edges++
          if(digs<H.length&&!enough(b[0],H[digs],left-Number(!dig)))continue
          const m={p,saved,digs,up,y,f,b}
          if(ranked){
            // Prefer clearing original rows, then low stacks with the
            // next hole open. Break ties in move generator order.
            const cleared=Math.max(a.length,y+f.rows.length)-b[0].length
            const cover=(b[0][0]>>H[digs])&1
            m.score=cleared*32-cover*16-b[0].length
            list.push(m)
          }else{
            explore(m)
            if(stopped||(!audit&&(!i?best===count[rootUpper]:arms[current]===all)))break outer
          }
        }
      }
      if(ranked)for(const m of list.sort((a,b)=>b.score-a.score)){
        explore(m)
        if(stopped||(!i?best===count[rootUpper]:arms[current]===all))break outer
      }
    }
    if(audit){
      validate(a,d,i,hold,result)
      values[i]=Math.max(values[i],count[result])
      if(id)exact.set(id,result)
    }
    return result
  }
  if(method==='reserve'||projectedRows){
    const r=oracle(0,0,index(held))
    rootUpper=r===2?all:r===1?diggers:0
  }
  try{
    if(rootUpper)visit(a,g,0,0,index(held))
  }catch(e){
    if(e!==timeout)throw e
    stopped=true
  }
  for(const key of Object.keys(arms))if(!arms[key])delete arms[key]
  return {stats,values,arms,events,pick,best,stopped,witnesses}
}

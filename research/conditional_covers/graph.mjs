// Physical states through lock five. Edges need no knowledge of the
// new previews. Only suffixes reachable after the fifth lock enter play.
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {bit,count,letters} from '../one_more_dig/matrix.mjs'
import {spawn,place,open,distance} from '../first_split/engine.mjs'

const holes=Object.fromEntries([...types].map(p=>
  [p,Array.from({length:10},(_,x)=>forms[p].filter(f=>f.rows[0]===1<<x))]))
const pool=Array.from({length:128},(_,m)=>letters(m))
const runs=count.map((n,m)=>m.toString(2).padStart(10,'0').split('1').reduce((s,r)=>s+Math.ceil(r.length/4),0))
const zero=[0n,0n,0n,0n]
export function layout(mask){
  const sizes=[count[mask]]
  while(sizes.length<6)sizes.push(sizes.at(-1)-1||7)
  const width=[1]
  for(const n of sizes.slice().reverse())width.unshift(n*width[0])
  return {sizes,width}
}

export function graph(pos,model='keys',motion=null,boundary=null,filter=null){
  if(motion||boundary||filter)assert.equal(model,'keys')
  const {h,q,mask}=pos
  assert(h.length===9&&q.length===5&&pos.hold&&mask)
  assert(['keys','gravity'].includes(model))
  const H=[...h].map(Number), {width,sizes}=layout(mask)
  const all=width.map(n=>(1n<<BigInt(n))-1n)
  const memo=new Map(),walks=new Map()
  const layers=Array.from({length:6},()=>[])
  const stats={visits:0,states:0,edges:0,bfs:0,physical:0}
  function visit(a,g,t,d,held,B){
    stats.visits++
    const x=H[d],left=2-t+d,late=t>=5,i=t-5
    // Only improvements beyond d are returned to a late caller.
    if(d===9)return zero
    let need=0
    for(let j=0;a[j]>>x&1;j++){
      need+=10-count[a[j]]
      if(need>4*left||runs[a[j]]>left)return late?zero:-1
    }
    const id=[g,t,d,held,B,...a].join('/')
    if(memo.has(id))return memo.get(id)
    if(filter&&t<5&&!filter(a,d,left))return -1
    stats.states++
    if(t===5&&boundary){
      const result=boundary(a,g,d,held)
      if(result[0]){
        terminal.set(result,layers[5].length)
        layers[5].push({id,values:result})
      }
      memo.set(id,result)
      return result
    }
    const choices=late?pool[B]:[q[t]]
    const actions=[],out=zero.slice()
    for(let j=0;j<choices.length;j++){
      const cur=choices[j]
      if(!spawn(a,g,x,cur))continue
      const next=late?((B^bit(cur))||127):B
      const won=zero.slice()
      outer:for(const p of cur===held?[cur]:[cur,held]){
        if(p!==cur&&!spawn(a,g,x,p))continue
        const must=left===1&&(a[0]>>x&1)
        for(let y=-1;y<=(must?0:left?a.length:-1);y++)
        for(const f of y<0?holes[p][x]:forms[p]){
          if(must&&y===0&&(a[0]^f.rows[0])!==1023)continue
          const b=place(a,g,x,f,y)
          if(!b)continue
          stats.edges++
          const digs=d+Number(y===-1)
          const sub=visit(b[0],b[1],t+1,digs,p===cur?held:cur,next)
          const plus=late&&digs>d&&digs>=6
          if(!late){
            if(t<4?sub<0:!sub[0])continue
          }else if(!(plus&&won[digs-6]!==all[i+1])&&!sub.some((m,k)=>m&~won[k]))continue
          if(!open(a,g,f,y)){
            const wk=[g,x,p,f.r,f.x,y,...a].join('/')
            if(!walks.has(wk)){
              walks.set(wk,motion?motion(a,g,x,f,y):distance(a,g,x,f,y,model==='gravity'))
              stats.bfs++
            }
            const n=walks.get(wk)
            if(!Number.isFinite(n)||(model==='keys'&&n+Number(p!==cur)>40))continue
          }
          if(late){
            if(plus)won[digs-6]=all[i+1]
            for(let k=0;k<4;k++)won[k]|=sub[k]
            if(won[3]===all[i+1])break outer
          }else{
            const to=t===4?terminal.get(sub):sub
            assert(Number.isInteger(to)&&to>=0)
            actions.push({key:[types.indexOf(p),f.r,f.x,y].join('/'),to})
          }
        }
      }
      if(late)for(let k=0;k<4;k++)out[k]|=won[k]<<BigInt(j*width[i+1])
    }
    let result
    if(late){
      result=out.some(Boolean)?out:zero
      if(t===5&&out[0]){
        terminal.set(out,layers[5].length)
        layers[5].push({id,values:out})
      }
    }else{
      result=actions.length?layers[t].length:-1
      if(result!==-1)layers[t].push({id,actions})
    }
    memo.set(id,result)
    return result
  }
  const terminal=new Map()
  const root=visit(pos.cap,9,0,0,pos.hold,mask)
  // Some live children have an inaccessible incoming edge. Drop orphans.
  const live=layers.map(()=>new Set())
  if(root!==-1)live[0].add(root)
  for(let t=0;t<5;t++)for(const i of live[t])
    for(const a of layers[t][i].actions)live[t+1].add(a.to)
  const indices=live.map(s=>new Map([...s].map((i,j)=>[i,j])))
  const tree=layers.map((l,t)=>[...live[t]].map(i=>{
    if(t===5)return l[i]
    const {id,actions}=l[i]
    return {id,actions:actions.map(a=>({key:a.key,to:indices[t+1].get(a.to)}))}
  }))
  stats.physical=tree.map(l=>l.length)
  return {tree,width,sizes,stats}
}

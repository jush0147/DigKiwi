import {types, forms} from '../last_source/solver.mjs'
import rules from '../../support/guideline.json' with {type:'json'}

const bit=p=>1<<types.indexOf(p)
const pop=Array.from({length:1024},(_,j)=>j.toString(2).split('1').length-1)
const holes={},poses={}
for(const p of types) {
  holes[p]=Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))
  const m=rules.minos[p]
  let cells=m.coords
  poses[p]=[]
  for(let r=0;r<4;r++) {
    const bottom=Math.min(...cells.map(x=>x[0])),left=Math.min(...cells.map(x=>x[1]))
    const rows=[]
    for(const [y,x] of cells) rows[y-bottom]|=1<<(x-left)
    const turns=[1,3,2].map(k=>{
      const to=(k+r)%4
      const list=p==='O'?[[0,0]]:k===2?[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]:
                 m.kicks[(k===1?'>':'<')+to]
      return {to,list}
    })
    poses[p].push({bottom,left,cells,shape:rows.join('.'),turns})
    cells=cells.map(([y,x])=>[m.width-1-x,y])
  }
}
const pathQueue=new Int32Array(4096),seen=new Int32Array(4096)
let round=0

function fits(a,g,h,rot,y,x) {
  for (let j=0;j<4;j++) {
    const pt=rot.cells[j], r=y+pt[0]-g,c=x+pt[1]
    if(c<0||c>9||r< -1||(r===-1 ? c!==h : a[r] & (1<<c)))return false
  }
  return true
}
function spawn(a,g,h,p) {
  return fits(a,g,h,poses[p][0],...rules.minos[p].spawn)
}
function open(a,g,f,y) {
  if(g+a.length>16)return false
  for(let j=0;j<f.rows.length;j++)
    for(let k=Math.max(0,y+j);k<a.length;k++) if(f.rows[j]&a[k])return false
  return true
}
// Minimum taps through hard drop. The upper bound grants unit gravity.
function distance(a,g,h,f,y,upper) {
  const p=f.p,P=poses[p],end=y+g
  let next=0
  if(++round===2147483647){seen.fill(0);round=1}
  function add(r,v,u,d) {
    if(!fits(a,g,h,P[r],v,u))return false
    if(u< -4||u>11||v<0||v>=64)throw Error('pose range')
    const id=(v<<6)|((u+4)<<2)|r
    if(seen[id]!==round){
      seen[id]=round
      pathQueue[next++]=(d<<12)|id
    }
    return true
  }
  add(0,...rules.minos[p].spawn,0)
  for(let j=0;j<next;j++) {
    const state=pathQueue[j],r=state&3,u=((state>>2)&15)-4,v=(state>>6)&63
    const d=(state>>12)+1,rot=P[r]
    let b=v
    while(fits(a,g,h,rot,b-1,u))b--
    if(rot.shape===f.shape && b+rot.bottom===end && u+rot.left===f.x)return d
    if(!upper&&d>=40)continue
    if(b<v)add(r,upper?v-1:b,u,d)
    add(r,v,u-1,d)
    add(r,v,u+1,d)
    for(const turn of rot.turns)for(const [dy,dx]of turn.list)
      if(add(turn.to,v+dy,u+dx,d))break
  }
  return Infinity
}

function place(a,g,h,f,y) {
  const rows=f.rows, start=y===-1?1:0
  let supported=y===-1
  for(let i=start;i<rows.length;i++){
    const r=y+i
    if(a[r]&rows[i])return
    if((r?a[r-1]:1023^(1<<h))&rows[i])supported=true
  }
  if(!supported||y+rows.length+g>20)return
  let b=a.slice(),clear=false
  for(let i=start;i<rows.length;i++) {
    const r=y+i
    b[r]|=rows[i]
    if(b[r]===1023)clear=true
  }
  if(clear)b=b.filter(x=>x!==1023)
  const height=y===-1?Math.max(3,g-1):clear?g:9
  if(b.length+height<=20)return [b,height]
}

const empty={mask:0,until:-1,proof:[]}
export function search(z,root,model='keys',full=false,budget=Infinity,upper=null) {
  const pool=z.mask,H=[...z.h].map(Number)
  if(!pool||z.q.length!==5||H.length<4||root.g<4||!z.held)throw Error('bad query')
  if(!['keys','gravity','drop','free'].includes(model))throw Error('mobility')
  if(model!=='drop'&&budget!==Infinity)throw Error('only truncate lower bounds')
  const memo=model==='free'&&upper ? upper : new Map(),atRoot=[]
  const counts={states:0,edges:0,walks:0,hits:0,visits:0}
  function node(a,g,t,d,hold) {
    if(counts.visits>=budget)return empty
    counts.visits++
    const left=2-t+d,h=H[d]
    let need=0
    for(let i=0;(a[i]>>h)&1;i++)need+=10-pop[a[i]]
    if(need>4*left)return empty
    const id=[t,d,g,hold,...a].join('/')
    if(memo.has(id)){counts.hits++;return memo.get(id)}
    const bound=upper&&model==='keys'?upper.get(id):null
    if(bound && !bound.mask){counts.hits++;return empty}
    counts.states++
    const last=t===5,src=z.q[t]
    let active=pool
    if(!last){
      if(!spawn(a,g,h,src))return empty
    } else for(const p of types)if((active&bit(p))&&!spawn(a,g,h,p))active&=~bit(p)
    const choices=last?[hold,...[...types].filter(x=>x!==hold&&(active&bit(x)))]:src===hold?[src]:[src,hold]
    let mask=0,until=-1,proof=[]
    moves:for(const p of choices) {
      const allowed=last&&p!==hold?active&bit(p):active
      if(!allowed||!spawn(a,g,h,p))continue
      const carry=p===src?hold:src
      const mustFill=left===1&&(a[0]>>h&1)
      for(let y=-1;y<=(mustFill?0:left?a.length:-1);y++) {
        for(const f of y<0?holes[p][h]:forms[p]){
          if(counts.visits>=budget)break moves
          if(mustFill&&y===0&&(f.rows[0]^a[0])!==1023)continue
          const b=place(a,g,h,f,y)
          if(!b)continue
          counts.edges++
          if(model==='drop'&&!open(a,g,f,y))continue
          const gain=d+Number(y===-1),done=gain===4
          const sub=done?null:node(b[0],b[1],t+1,gain,carry)
          let hit=done?allowed:sub.mask
          if(!hit)continue
          const length=done?6:sub.until===6?6:1+sub.until
          if(!full&&!(hit&~mask) && (hit!==mask||length<=until))continue
          if(model!=='free'&&model!=='drop'&&!open(a,g,f,y)){
            counts.walks++
            const n=distance(a,g,h,f,y,model==='gravity')
            if(!Number.isFinite(n))continue
            if(model!=='gravity'&&n===40)hit&=last?bit(p):p===src?127:0
            if(!hit)continue
          }
          const step=[types.indexOf(p),f.r,f.x,y]
          if(t===0&&full)atRoot.push({step,hit,length})
          const union=mask|hit
          // Keep the longest proof covering the current union. A larger
          // union invalidates every previous single-child proof.
          const replace=hit===union&&(mask!==union||length>until)
          const add=replace?hit:hit&~mask
          for(let k=0;k<7;k++)if(add>>k&1)proof[k]=done?[step]:[step,...sub.proof[k]]
          if(replace)until=length
          else if(union!==mask)until=0
          mask=union
          if(!full&&mask===pool&&until===6)break moves
          if(bound&&mask===bound.mask&&until===bound.until)break moves
        }
      }
    }
    const result={mask,until,proof}
    memo.set(id,result)
    return result
  }
  return {...node(root.cap,root.g,0,0,z.held),counts,atRoot}
}

// If geometry and a constructive subset agree on BOTH outputs, omit
// motion search. Otherwise return the two bounds and mark unresolved.
export function screen(z,w) {
  const tests=[]
  function run(model,limit) {
    const r=search(z,w,model,false,limit)
    tests.push([model,r.mask,r.until,r.counts.visits])
    return r
  }
  const verdict=(stage,a,b=a)=>({stage,tests,lo:a,hi:b})
  const same=(a,b)=>a.mask===b.mask&&a.until===b.until
  const quick=run('drop',256)
  if(quick.mask===z.mask&&quick.until===6)return verdict('quick',quick)
  const cap=run('free')
  if(same(quick,cap))return verdict('capped',quick,cap)
  const low=quick.counts.visits===256?run('drop'):quick
  if(low.mask&~cap.mask || low.mask===cap.mask&&low.until>cap.until)throw Error('bad bracket')
  return verdict(same(low,cap)?'drop':'open',low,cap)
}

// One relaxed traversal builds per-state certificates. Test only the
// edges in the root proof. If necessary, recover the exact answer with
// the same constructive solver, retaining every valid upper bound.
export function guided(z,w) {
  const upper=new Map(),bound=search(z,w,'free',false,Infinity,upper)
  const checked=new Map()
  let walks=0,edges=0
  function test(){
    for(let i=0;i<7;i++)if(bound.mask>>i&1){
      const path=bound.proof[i]
      let a=w.cap,g=w.g,d=0
      for(const [t,step]of path.entries()){
        const [j,r,x,y]=step,p=types[j],h=Number(z.h[d]),cur=z.q[t]??types[i]
        const f=forms[p].find(v=>v.r===r&&v.x===x)
        if(!spawn(a,g,h,cur)||!spawn(a,g,h,p))throw Error('bad relaxed spawn')
        if(!open(a,g,f,y)){
          const id=[g,h,p,r,x,y,...a].join('/')
          if(!checked.has(id)){
            walks++
            checked.set(id,distance(a,g,h,f,y,false))
          }
          if(checked.get(id)+Number(p!==cur)>40)return false
        }
        edges++
        ;[a,g]=place(a,g,h,f,y)
        d+=Number(y===-1)
      }
      if(d!==4)throw Error('missing dig')
    }
    return true
  }
  const direct=test()
  const result=direct?bound:search(z,w,'keys',false,Infinity,upper)
  const visits=bound.counts.visits+(direct?0:result.counts.visits)
  return {result,direct,visits,walks:walks+result.counts.walks,edges}
}

// Shared by the two-reveal solver.
export {spawn, place, open, distance}

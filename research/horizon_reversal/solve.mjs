import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {bit,count,letters} from '../one_more_dig/matrix.mjs'
import {spawn,place,open,distance} from '../first_split/engine.mjs'

const holes=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,x)=>forms[p].filter(f=>f.rows[0]===1<<x))]))
const pieces=Array.from({length:128},(_,m)=>letters(m))
const after=(m,p)=>(m^bit(p))||127
const runs=count.map((n,m)=>m.toString(2).padStart(10,'0').split('1').reduce((a,s)=>a+Math.ceil(s.length/4),0))
export const pop=m=>m===0n?0:m.toString(2).replaceAll('0','').length
export function words(mask,n) {
  if(!n)return ['']
  return pieces[mask].flatMap(p=>words(after(mask,p),n-1).map(s=>p+s))
}
const empty={win:0n,full:0n}
const sig=s=>s.join('/')

// A physical node before lock t+1 sees min(t+1,N) unknown letters.
// Represent all their legal continuations in one bitset. After lock five
// every required letter has been disclosed, even at the longest horizon.
export function solve(pos,H,model='keys',proof=false){
  const K=H.length,N=K-3,depth=K+2
  assert(K>=5&&K<=9&&pos.q.length===5&&!/(.)\1/.test(H))
  assert(['keys','gravity','free'].includes(model))
  const h=[...H].map(Number),memo=new Map(),walks=new Map(),roots={}
  const stats={states:0,early:0,edges:0,bfs:0,groups:0}
  const sizes=[count[pos.mask]]
  while(sizes.length<N)sizes.push((sizes.at(-1)-1)||7)
  const width=[1]
  for(const x of sizes.slice().reverse())width.unshift(x*width[0])
  const all=width.map(n=>(1n<<BigInt(n))-1n)
  function visit(a,g,t,d,held,B){
    const left=2-t+d,x=h[d],late=t>=5
    const i=late?t-5:0
    let need=0
    for(let j=0;(a[j]>>x)&1;j++){
      need+=10-count[a[j]]
      if(need>4*left||runs[a[j]]>left)return empty
    }
    const id=[g,t,d,held,B,...a].join('/')
    if(memo.has(id))return memo.get(id)
    stats.states++
    if(!late)stats.early++
    const choices=late?pieces[B]:[pos.q[t]]
    const mask=all[late?i+1:0]
    const group=width[t+1]??1
    let win=0n,full=0n
    const arcs=proof?[]:null
    for(let j=0;j<choices.length;j++){
      const cur=choices[j],lo=BigInt(late?j*width[i+1]:0)
      if(!spawn(a,g,x,cur))continue
      let won=0n,union=0n
      const nextB=late?after(B,cur):B
      outer:for(const p of cur===held?[cur]:[cur,held]){
        if(p!==cur&&!spawn(a,g,x,p))continue
        const mustFill=left===1&&(a[0]>>x&1)
        for(let y=-1;y<=(mustFill?0:left?a.length:-1);y++)
        for(const f of y<0?holes[p][x]:forms[p]){
          if(mustFill&&y===0&&(a[0]^f.rows[0])!==1023)continue
          const b=place(a,g,x,f,y)
          if(!b)continue
          stats.edges++
          const stop=y===-1&&d+1===K
          const sub=stop?{win:mask,full:mask}:visit(b[0],b[1],t+1,d+Number(y===-1),p===cur?held:cur,nextB)
          if(!sub.full)continue
          if(t&&!(sub.full&~union)&&!(sub.win&~won))continue
          if(model!=='free'&&!open(a,g,f,y)){
            const key=[g,x,p,f.r,f.x,y,...a].join('/')
            if(!walks.has(key)){
              stats.bfs++
              walks.set(key,distance(a,g,x,f,y,model==='gravity'))
            }
            if(walks.get(key)>40-Number(p!==cur)&&model==='keys')continue
            if(!Number.isFinite(walks.get(key)))continue
          }
          const step=[types.indexOf(p),f.r,f.x,y]
          if(!t){
            roots[sig(step)]={win:sub.win,full:sub.full,...(proof?{step,sub}:{})}
          }
          union|=sub.full
          // In a group the player cannot yet tell the words apart.
          // Pick a single action for the entire group, including losses.
          let use=sub.win&~won
          if(group>1&&won&&use){
            use=0n
            const span=BigInt(group),part=all[t+1]
            let add=sub.win&~won
            while(add){
              const start=BigInt(Math.floor(((add&-add).toString(2).length-1)/group))*span
              const block=part<<start
              stats.groups++
              if(pop(sub.win&block)>pop(won&block)){
                use|=sub.win&block
                won&=~block
              }
              add&=~block
            }
          }
          if(use){
            if(proof)arcs.push({step,use:use<<lo,lo,sub})
            won|=use
          }
          if(t&&won===mask)break outer
        }
      }
      win|=won<<lo
      full|=union<<lo
    }
    const value=win?(proof?{win,full,arcs}:{win,full}):empty
    if(!win)assert(!full)
    if(t)memo.set(id,value)
    return value
  }
  const result=visit(pos.cap,9,0,0,pos.hold,pos.mask)
  const perU=width[1]
  function slice(m,j){return m>>BigInt(j*perU)&all[1]}
  function route(key,index){
    assert(proof)
    const {step,sub}=roots[key]
    const moves=[step]
    let node=sub,b=1n<<BigInt(index)
    while(node.arcs){
      assert(node.win&b)
      const arc=node.arcs.findLast(e=>e.use&b)
      assert(arc)
      moves.push(arc.step)
      node=arc.sub
      b>>=arc.lo
    }
    assert(moves.length<=depth)
    return moves
  }
  return {roots,result,stats,perU,slice,route}
}

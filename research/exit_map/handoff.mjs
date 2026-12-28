// Post hoc diagnostics. Evaluate the value before each subsequent
// lock and the value after committing its landing, before the reveal.
// Inputs are individual public observations. Only the scorer compares
// those numbers with the next observation and the final outcome.
import {normalize} from './price.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {spawn,place,open,distance} from '../first_split/engine.mjs'
import {cells,move,spawn as start} from '../../deploy/physics.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'

function action(o,keys){
  const p=keys.reduce((s,k)=>move(o,s,k),start(o.rows,o.current))
  const row=Math.min(...cells(p).map(([y,x])=>y)),column=Math.min(...cells(p).map(([y,x])=>x))
  return normalize(o,{piece:p.piece,rotation:p.r,column,row})
}

function tail(o,D,T){
  if(D<=0)return {win:1}
  if(D>T)return {}
  const g0=o.garbage_rows
  assert(T<=7&&D>=T-1&&g0>=D-1)
  const old=o.rows.slice(0,g0).reverse().map(x=>Math.log2(1023^x))
  const holes=D<=g0?[old[D-1]]:[0,1,2,3,4,5,6,7,8,9].filter(x=>x!==old.at(-1))
  const H=old.slice(0,D-1),q=o.current+o.next.join('')
  let pool=types
  for(let j=0;j<6;j++){
    pool=pool.replace(q[j],'')
    if((o.locked+j+2)%7===0)pool=types
  }
  const xs=T===7?pool:'-'
  const cap=o.rows.slice(g0)
  while(cap.at(-1)===0)cap.pop()
  const options={}
  for(const x of xs){
    const seq=q+x
    const cache=new Map()
    // With a fixed seventh piece, it will be public before the next
    // decision. The root choice is still shared across these calls.
    function solve(a,g,hld,d,t){
      if(d===D)return {mask:1023,value:holes.length}
      if(t-d>T-D)return {mask:0,value:0}
      const id=[g,hld,d,t,...a].join('.')
      if(cache.has(id))return cache.get(id)
      const cur=seq[t],last=d===D-1,seen=g>=D-d
      let mask=0,value=0
      for(const z of last?holes:[H[d]]){
        if(!spawn(a,g,z,cur))continue
        for(const p of new Set([cur,hld])){
          if(!spawn(a,g,z,p))continue
          for(const f of forms[p]){
            const top=t-d<T-D?a.length:-1
            for(let y=-1;y<=top;y++){
              if(y<0&&f.rows[0]!==1<<z)continue
              const b=place(a,g,z,f,y)
              if(!b)continue
              const r=solve(...b,p===cur?hld:cur,d+(y===-1),t+1)
              const m=last?(r.mask&1<<z):r.mask
              if(!m)continue
              if(!open(a,g,f,y)&&distance(a,g,z,f,y,false)+Number(p!==cur)>40)continue
              mask|=m
              value=Math.max(value,seen?count[m]:r.value)
              if(!t){
                const key=[types.indexOf(p),f.r,f.x,y].join('/')
                options[key]=(options[key]||0)+(seen?count[m]:r.value)
              }
            }
          }
        }
      }
      const r={mask,value:seen?count[mask]:value}
      cache.set(id,r)
      return r
    }
    solve(cap,g0,o.hold,0,0)
  }
  return Object.fromEntries(Object.entries(options).map(([k,v])=>[k,v/(holes.length*xs.length)]))
}
// Integrate precisely the relevant signals released by one actual lock.
// The real transition gives the cap and refill height, independent of
// those signals. Replace each new variable before evaluating any child.
function checkExpectation(tr,j,target,T,answer){
  const before=tr[j][0],after=tr[j+1][0],left=T-j-1
  const D=target-tr[0][0].remaining+after.remaining
  const needed=target-tr[0][0].remaining+before.remaining
  if(D<=0||D>left){assert.equal(answer,Number(D<=0));return 1}
  let possible='-'
  if(left>=6){
    possible=types
    for(const [k,p] of [before.current,...before.next].entries()){
      possible=possible.replace(p,'')
      if((before.locked+k+2)%7===0)possible=types
    }
  }
  const hidden=before.garbage_rows<needed
  const shown=after.garbage_rows>=D
  const pos=after.garbage_rows-D
  const holes=hidden&&shown?[0,1,2,3,4,5,6,7,8,9].filter(h=>before.rows[0]!== (1023^1<<h)):[-1]
  let total=0
  for(const p of possible)for(const h of holes){
    const obs=structuredClone(after)
    if(p!=='-')obs.next[4]=p
    if(h!==-1)obs.rows[pos]=1023^1<<h
    const v=tail(obs,D,left)
    total+=Math.max(0,...Object.values(v))
  }
  const n=possible.length*holes.length
  assert(Math.abs(total/n-answer)<1e-9,JSON.stringify({j,target,T,n,total,answer}))
  return n
}

const [s,d]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(f)).toString().trim()
const records=[]
for(const z of read(d+'/survey.gz').split('\n').map(JSON.parse)){
  if(!z.keys)continue
  const id=String(z.i).padStart(2,'0')
  const orig=read(s+'/'+id+'.jsonl.gz').split('\n').map(JSON.parse).slice(z.t,-1)
  const [[t,[arm]]]=JSON.parse(read(d+'/forks/'+id+'.json.gz'))
  assert.equal(t,z.t)
  const w=orig.map(r=>[r.observation,r.decision.inputs])
  for(const [kind,tr]of [['wide',w],['new',arm.trace]]){
    const first=action(...tr[0])
    assert.equal(first,kind==='wide'?z.wide:z.key)
    const o=w[0][0]
    for(const long of [0,1]){
      const target=z.g+long,T=target+1
      const initial=long?z.menu[first][1]/z.unit:count[z.menu[first][0]]/(z.g<5?1:
        7-((o.locked+7)%7))
      let q=initial
      const steps=[]
      for(let j=1;j<T;j++){
        const [obs,keys]=tr[j],a=action(obs,keys)
        const D=target-o.remaining+obs.remaining
        const branches=checkExpectation(tr,j-1,target,T,q)
        const menu=tail(obs,D,T-j)
        const v=Math.max(0,...Object.values(menu))
        const taken=D<=0?1:menu[a]||0
        // If even the chosen landing cannot win, no reveal can revive it.
        assert(q>0||v===0)
        assert(q<1||v===1)
        steps.push({lock:j+1,branches,a,D,menu,v,taken,reveal:v-q,loss:v-taken})
        q=taken
      }
      const hit=Number(o.remaining-tr[T][0].remaining>=target)
      assert.equal(q,hit)
      const sum=k=>steps.reduce((s,r)=>s+r[k],0)
      const reveal=sum('reveal'),loss=sum('loss')
      assert(Math.abs(initial+reveal-loss-hit)<1e-10)
      records.push({i:z.i,t,long,kind,initial,hit,reveal,loss,steps})
    }
  }
}
writeFileSync(d+'/handoff.jsonl',records.map(v=>JSON.stringify(v)+'\n').join(''))
for(const long of [0,1])for(const kind of ['wide','new']){
  const a=records.filter(z=>z.long===long&&z.kind===kind)
  const sum=f=>a.reduce((s,v)=>s+f(v),0)
  console.log(long,kind,a.length,'initial reveal loss hit',...['initial','reveal','loss','hit'].map(k=>sum(v=>v[k])),
    'loss by move',...Array.from({length:7},(_,j)=>sum(v=>v.steps[j]?.loss||0)))
}

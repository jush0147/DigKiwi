import {roots,actions,complete} from './engine.mjs'
import {filter as progress} from './progress.mjs'
import {pair} from './separate.mjs'
import assert from 'node:assert/strict'
import {mass,lock} from '../exit_control/paths.mjs'
import {spawn} from '../first_split/engine.mjs'
import {decode} from '../column_return/decoder.mjs'
import {key} from '../return_path/paths.mjs'
import {writeFileSync} from 'node:fs'
import {gzipSync} from 'node:zlib'

const bit=i=>1n<<BigInt(i)
function minimum(rows){
  // Drop supersets. A small exact transversal search covers the residual.
  const list=[...new Set(rows)]
  list.sort((a,b)=>a<b?-1:a>b?1:0)
  const todo=[]
  let units=0n
  for(const m of list){
    if((m&-m)===m)units|=m
    else if(!(units&m)&&!todo.some(v=>(m&v)===v))todo.push(m)
  }
  function rec(left){
    if(!left.length)return 0n
    let best=null
    for(let i=left[0];i;i&=i-1n){
      const b=i&-i
      const solution=b|rec(left.filter(k=>!(k&b)))
      if(!best||size(solution)<size(best))best=solution
    }
    return best
  }
  const kept=units|rec(todo)
  assert(rows.every(r=>r&kept))
  return kept
}
const size=m=>m.toString(2).replaceAll('0','').length
function analyze(ends,m,filter){
  let live=0n,forced=0n,targets=0,shares=0,max=0
  const masks=new Set()
  for(const [k,{via,d}] of ends)if(filter(k,d)){
    targets++
    max=Math.max(max,via.length)
    if(via.length>1)shares++
    let mask=0n
    for(const a of via)mask|=bit(a)
    if(via.length===1)forced|=mask
    live|=mask
    masks.add(mask)
  }
  const data=[targets,shares,max,size(live),size(forced)]
  if(live===forced)return {data:[...data,...Array(4).fill(size(live))],special:null}
  const single=minimum([...masks])
  let before=[...masks],steps=[]
  for(let k=2;k<=m;k++){
    const next=new Set(before)
    for(const a of masks)if((a&-a)!==a)
      for(const b of before)if((a&b)!==0n)next.add(a&b)
    for(const a of next)if((a&-a)===a)forced|=a
    steps.push(size(forced))
    if(next.size===before.length||live===forced){before=[...next];break}
    before=[...next]
  }
  const joint=minimum(before)
  return {data:[...data,size(single),steps[0],size(forced),size(joint)],
    special:{masks:[...masks].map(String),single:String(single),joint:String(joint)}}
}
function pairCheck(z,a,probe,ends,j){
  const sets=probe.map(({f,y})=>{
    const [b,g]=lock(a.a,a.g,z.H[a.d],f,y,z.rem-a.d)
    const via=ends.get(key({a:b,g,d:a.d,r:f.p===z.q[1]?a.r:z.q[1]})).via
    return via
  })
  assert.deepEqual(sets[0].filter(x=>sets[1].includes(x)),[j])
  return sets.every(v=>v.length>1)
}
const columns='ends shared max live one min1 two forced min'.split(' ')
const head=['game','turn','letters','locks','first','tested','paths','proofs','clears','provedClear','digs','provedDig','bothShared','fallback','cheap','attempts','supported','survive','privateNext','pairNext']
const modes=['any','dig','both','clean']
const out=[[...head,...modes.flatMap(n=>columns.map(s=>n+'_'+s))]],exceptions=[]
let states=0,ms=0,msFull=0,msFilter=0,msCheck=0
for(const x of roots()){
  const {i,t,z}=x
  const {first,locks,firstIDs}=actions(x)
  const start=performance.now()
  const proofs=first.map(a=>pair(z,a))
  const afterProof=performance.now()
  const filtered=progress(z,first)
  const mid=performance.now()
  const {ends,tested,count}=complete(x,first)
  ms+=afterProof-start
  msFilter+=mid-afterProof
  msFull+=performance.now()-mid
  states+=first.length
  let share=0
  for(const [j,p]of proofs.entries())if(p)share+=Number(pairCheck(z,first[j],p,ends,j))
  const row=[i,t,z.pool.length,locks,first.length,tested,count,proofs.filter(Boolean).length]
  for(const prop of ['c','d'])row.push(first.filter(a=>a[prop]).length,first.filter((a,j)=>a[prop]&&proofs[j]).length)
  row.push(share,proofs.filter(p=>p?.[0].cols).length,filtered.s.free,filtered.s.try,filtered.s.supported)
  const check=performance.now()
  // Invert a single private endpoint per first state without its original landing.
  let survive=0,pairNext=0
  const live=new Set(),verified=new Set(),privateNext=new Set()
  // Also count evidence surviving the *third* active spawn. All new
  // garbage is below the visible holes used by this check.
  for(const [j,p]of proofs.entries()){
    if(p&&p.every(({f,y})=>{
      const a=first[j]
      const [b,g]=lock(a.a,a.g,z.H[a.d],f,y,z.rem-a.d)
      return spawn(b,g,z.H[a.d],z.q[2])
    }))pairNext++
  }
  for(const [k,{d,via}]of ends){
    const [_,g,r,...masks]=k.split('/')
    const a=masks.map(Number)
    if(spawn(a,Number(g),z.H[d],z.q[2])){
      survive++
      if(via.length===1)privateNext.add(via[0])
    }
    if(d&&mass(a)<=mass(z.a))for(const j of via)live.add(j)
    if(via.length!==1||verified.has(via[0]))continue
    const targets=decode(z,{a,g:Number(g),d,r})
    assert(targets.paths.length>0)
    for(const path of targets.paths){
      const [u]=path.split(' ')
      assert.equal(firstIDs.get(u),via[0])
    }
    verified.add(via[0])
  }
  row.push(survive,privateNext.size,pairNext)
  assert.equal(verified.size,first.length)
  assert.deepEqual(first.map((_,j)=>live.has(j)),filtered.live)
  msCheck+=performance.now()-check
  const filters=[()=>true,(_,d)=>d>=1,(_,d)=>d===2,(k,d)=>d>=1&&mass(k.split('/').slice(3).map(Number))<=mass(z.a)]
  const extras={}
  for(const [idx,f]of filters.entries()){
    const {data,special}=analyze(ends,z.pool.length,f)
    if(special)extras[modes[idx]]=special
    row.push(...data)
  }
  if(Object.keys(extras).length||locks>first.length)exceptions.push({i,t,letters:z.pool,first:first.map(a=>a.step),...extras})
  out.push(row)
}
assert.equal(out.length,3678)
const dir=process.argv[2]
writeFileSync(dir+'/windows.csv',out.map(r=>r.join(',')+'\n').join(''))
writeFileSync(dir+'/sets.json.gz',gzipSync(JSON.stringify(exceptions)))
console.log({states,ms,msFull,msFilter,msCheck,exceptions:exceptions.length})

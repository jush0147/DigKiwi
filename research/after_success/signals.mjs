// A second evaluation of the selected #307 game. Only published
// physical witnesses are needed. Solve by grouping full histories.
import assert from 'node:assert/strict'
import {gunzipSync,gzipSync} from 'node:zlib'
import {readFileSync,writeFileSync} from 'node:fs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
const d=process.argv[2]
const read=f=>gunzipSync(readFileSync(f)).toString().trim().split('\n').map(JSON.parse)
const root=read(new URL('../exit_map/blind/85.jsonl.gz',import.meta.url))[45].observation
const records=read(d+'/routes.gz')
const group=(a,key)=>{
  const m=new Map()
  for(const x of a){
    const k=key(x)
    if(!m.has(k))m.set(k,[])
    m.get(k).push(x)
  }
  return [...m.values()]
}
const byWord=group(records,x=>x.xy)
assert.equal(byWord.length,12)
const col=[...'0123456789'].map(Number)
const worlds=col.filter(r=>r!==3).flatMap(r=>col.filter(s=>s!==r).map(s=>({r,s})))
const score=a=>a.length*100+a.filter(z=>z.last).length
const max=choices=>choices.reduce((a,b)=>score(a)>=score(b)?a:b,[])

// Step 3 commits the first two placements of each successful
// suffix. Step 5 is the last possible decision before seeing S.
function evaluate(rows,signals){
  const see=({r,s})=>(signals.includes('R')?r:'')+'/'+(signals.includes('S')?s:'')
  return group(worlds,see).flatMap(block=>
    max(group(rows,z=>z.path.slice(0,2).join(' ')).map(prefix=>
      group(block,w=>w.r+'/'+(signals.includes('S')?w.s:'')).flatMap(part=>
        max(group(prefix.filter(z=>z.r===part[0].r),z=>z.path[2]).map(choices=>
          part.map(({r,s})=>{
            const z=choices.find(z=>z.next[s])||choices[0]
            return {r,s,xy:z.xy,path:z.path,end:z.end,last:z.next[s]?.[0]||null}
          })))))))
}
const first={L:['6/3/4/-1','1/0/0/0'],O:['1/0/0/1','6/3/4/-1']}
const counts=[],witnesses=[]
const policy=new Map()
let locks=0
function verify(arm,z){
  const {xy,r,s,end}=z
  const path=[...first[arm],...z.path,...(z.last?[z.last]:[])]
  let obs=structuredClone(root)
  // Only the two first new holes and first two letters matter.
  // Fill surplus previews with a legal continuation ignored by policy.
  const draws=xy+[...'IOZL'].filter(p=>!xy.includes(p)).join('')+'IOTSZJL'
  const keys=[]
  for(const [j,k]of path.entries()){
    const [p,rotation,column,y]=k.split('/').map(Number)
    const a=replay(obs,'',[[p,rotation,column,y]],false)
    assert.ok(a.steps)
    const inputs=a.steps[0].keys
    const dig=root.remaining-obs.remaining
    const seen=dig+obs.garbage_rows-5
    const signal=[arm,j,xy.slice(0,j),seen>=1?r:'-',seen>=2?s:'-'].join('/')
    const decision=JSON.stringify([k,inputs])
    if(policy.has(signal))assert.equal(policy.get(signal),decision)
    policy.set(signal,decision)
    keys.push(inputs)
    const landing=plan(obs,{action:'play',piece:'IOTSZJL'[p],rotation,column,
      row:y+obs.garbage_rows,inputs})
    const {expected:rows,locked,remaining,garbage_rows:g,refill}=predict(obs,landing)
    for(let b=0;b<refill;b++)rows[refill-1-b]=1023^(1<<((seen+b)%2?s:r))
    const ac=afterHold(obs,inputs[0]==='Hold')
    obs={current:ac.queue[0],hold:ac.hold,next:[...ac.queue.slice(1),draws[j]],rows,locked,remaining,garbage_rows:g}
    if(j===1)assert.deepEqual([rows.slice(g).filter(Boolean),g,obs.hold],[[3],arm==='O'?8:4,'I'])
    if(j===6)assert.deepEqual([rows.slice(g).filter(Boolean),g,obs.hold],end)
    locks++
  }
  assert.equal(root.remaining-obs.remaining,6+Number(!!z.last))
  witnesses.push({arm,xy,r,s,path,keys})
}
for(const rows of byWord){
  const xy=rows[0].xy,v={xy}
  for(const sig of ['','R','S','RS']){
    const a=evaluate(rows,sig)
    assert.equal(a.length,63)
    const reach=new Set(rows.map(z=>z.r))
    assert.equal(reach.size,7)
    assert.equal(new Set(a.map(z=>z.r*10+z.s)).size,63)
    assert(a.every(z=>reach.has(z.r)))
    v[sig||'late']=a.filter(z=>z.last).length
    if(!sig||sig==='RS')for(const z of a)verify(sig?'O':'L',z)
  }
  counts.push(v)
}
const totals=Object.fromEntries(['late','R','S','RS'].map(k=>[k,counts.reduce((n,v)=>n+v[k],0)]))
assert.equal(totals.late,487)
assert.equal(totals.RS,536)
const data={totals,counts,locks,decisions:policy.size,worlds:witnesses.length}
writeFileSync(d+'/witness.gz',gzipSync(witnesses.map(z=>JSON.stringify(z)+'\n').join('')))
writeFileSync(d+'/signals.json',JSON.stringify(data,null,1)+'\n')
console.log(data)

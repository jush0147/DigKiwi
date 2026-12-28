import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {types,forms} from '../last_source/solver.mjs'
import {place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {position,start} from '../horizon_reversal/positions.mjs'
import {words} from '../horizon_reversal/solve.mjs'
import {rows} from './inputs.mjs'
import {graph} from './graph.mjs'
import {compile} from './demands.mjs'
import {first} from './reduce.mjs'
import {challenges} from './challenge.mjs'

const r=rows.find(r=>r.panel==='reference'&&r.i===19)
assert(r.rows.every(s=>!s.upper))
const v=position(r.panel,r.i),board=start(v,v.h,'L')
const data=graph(v),c=compile(data),original=first(data,c,r)
const certs=challenges(data,v,'L')
assert.deepEqual(certs.map(x=>x.mask),original.info.L.joint)
assert.deepEqual(certs.map(x=>x.mask),['1','406','3c0'])
const keys=original.keys.map(a=>{assert.equal(a.length,1);return a[0]})

// Cross-check every obligation with the earlier solver's complete union
// table. Each test has at most one requirement per revealed V. Feasible
// first moves are therefore just the intersection of the singleton sets.
function eligible(word,k){
  const a=r.rows[k-6],u=word[0]
  const options=words(v.mask,k-3).filter(w=>w[0]===u)
  const i=options.indexOf(word.slice(0,k-3))
  assert(i>=0)
  let mask=0n
  for(const [j,key]of keys.entries()){
    const value=a.byU[u].actions[key]?.[2]||'0'
    if(BigInt('0x'+value)>>BigInt(i)&1n)mask|=1n<<BigInt(j)
  }
  return mask
}

// Construct short positive witnesses. The first five actions come from
// the physical graph. Search the now fully visible remainder and accept
// only complete button sequences replayed by the deployment simulator.
function proof(key,word,k){
  const index=words(v.mask,6).indexOf(word)
  assert(index>=0)
  const trace=[]
  function suffix(a,g,d,held){
    const t=trace.length,x=+v.h[d],cur=word[t-5]
    if(d===k){
      const {steps}=replay(board,word.slice(1),trace,false)
      if(!steps)return
      assert.equal(steps.reduce((n,s)=>n+s.digs,0),k)
      assert(t<=k+2)
      return steps.map(s=>s.keys)
    }
    const free=2-t+d
    for(const p of new Set([cur,held]))for(let y=-1;y<=(free?a.length:-1);y++)
    for(const f of forms[p]){
      if(y<0&&f.rows[0]!==1<<x)continue
      const b=place(a,g,x,f,y)
      if(!b)continue
      trace.push([types.indexOf(p),f.r,f.x,y])
      const w=suffix(...b,d+Number(y<0),p===cur?held:cur)
      trace.pop()
      if(w)return w
    }
  }
  function prefix(t,i){
    const node=data.tree[t][i]
    if(t===5){
      if(!(node.values[k-6]>>BigInt(index)&1n))return
      const [g,time,d,held,,...a]=node.id.split('/')
      assert.equal(+time,5)
      return suffix(a.map(Number),+g,+d,held)
    }
    for(const move of node.actions){
      if(!t&&move.key!==key)continue
      trace.push(move.key.split('/').map(Number))
      const path=prefix(t+1,move.to)
      trace.pop()
      if(path)return path
    }
  }
  const inputs=prefix(0,0)
  assert(inputs)
  return inputs
}

const examples=[]
for(const {mask,demands}of certs){
  assert.equal(new Set(demands.map(([w])=>w[1])).size,demands.length)
  const covers=demands.map(([w,k])=>eligible(w,k))
  const common=covers.reduce((a,b)=>a&b)
  assert.equal(common.toString(16),mask)
  const routes={}
  for(const [i,key]of keys.entries())if(common>>BigInt(i)&1n){
    const paths=demands.map(([word,k])=>proof(key,word,k))
    for(const path of paths)assert.deepEqual(path[0],paths[0][0])
    routes[key]=paths
  }
  examples.push({mask,demands,individual:covers.map(x=>x.toString(16)),routes})
}
const encoded=JSON.stringify({id:r.id,board,opening:v.opening,keys,summary:original.info.L,examples},null,2)+'\n'
if(process.argv[2]==='--save'&&process.argv[3])writeFileSync(process.argv[3],encoded,{flag:'wx'})
else assert(encoded===readFileSync(new URL('evidence/game12.json',import.meta.url),'utf8').replaceAll('\r\n','\n'))
console.log('Checked all supporting first moves',examples.map(e=>[e.mask,e.demands,e.individual]))

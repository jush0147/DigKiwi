import {readFileSync} from 'node:fs'
import {performance} from 'node:perf_hooks'
import assert from 'node:assert/strict'
import {search,solve,policy,losses} from './decide.mjs'

function measure(o,reverse){
  let f,g
  const clock={}
  for(const mode of reverse?['exact','full']:['full','exact']){
    const s=performance.now()
    const result=search(o,mode)
    clock[mode]=performance.now()-s
    if(mode==='full')f=result
    else g=result
  }
  assert.deepEqual(g.scores,f.scores)
  assert(g.e.stats.nodes<=f.e.stats.nodes&&g.e.stats.paths<=f.e.stats.paths)
  const choices={},pool=f.e.pool
  let feasible
  for(const h of pool){
    const full=f.trees[h],base=g.first[h]
    assert.equal(base.value[0]>=0,full.value[0]>=0)
    if(full.value[0]<0)continue
    if(!feasible){
      feasible=search(o,'feasible')
      assert.deepEqual(feasible.scores,f.scores)
      assert(g.e.stats.nodes<=feasible.e.stats.nodes&&feasible.e.stats.nodes<=f.e.stats.nodes)
    }
    const {start,best,lock,keep,protectedTree}=losses(f,g.first,h)
    const stages=g.log.map(v=>v.values[h])
    for(const k of [1,2,3]){
      const ref=solve(f.e,f.e.rows[h].filter(r=>r.k<=k))
      assert.equal(ref.value[0],stages[k-1])
    }
    const scripts={base:policy(base),patch:policy(full,base),keep:policy(protectedTree),
                   exact:policy(g.trees[h]),full:policy(full)}
    choices[h]={start,best,lock,keep,stages,scripts}
  }
  return {t:o.locked,pool,reverse,clock,scores:g.scores,full:f.log[0],exact:g.log,
          viable:(feasible??g).log.at(-1),choices}
}
const data=readFileSync(0,'utf8').trim().split('\n').map(JSON.parse)
const end=data.pop()
assert(end.strategy==='wide'&&end.source==='reject'&&end.bound===null&&end.limit===240)
let j=0
for(const {observation:o,decision:d}of data){
  if(!o.hold||o.locked%7!==3||o.garbage_rows<9||o.locked>229||d.action!=='play')continue
  console.log(JSON.stringify(measure(o,Boolean((Number(process.argv[2])+j++)%2))))
}

// Second backup, splitting scenario sets explicitly. Shares enumeration
// of the legal placements only. Cross-checks root and observed-prefix values.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
import {decode,solve,types} from './solve.mjs'
import {group} from '../hold_order/search.mjs'
import {normalize} from '../exit_map/price.mjs'
const read=k=>gunzipSync(readFileSync('blind/'+k+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const wide=read('wide')
function price(node,worlds){
  if(!node)return 0
  if(!node.arcs.size){
    if(!node.rows)return 0
    const win=new Set()
    for(const r of node.rows)for(const j of worlds){
      if(r.mask&1<<j.index)for(let c=0;c<7;c++)
        if(r.bonus.mask&1<<c)win.add(j.index*7+c)
    }
    return win.size
  }
  const parts=group(worlds,w=>w.word[node.j])
  let best=0
  for(const a of node.arcs.values()){
    let n=0
    for(const set of parts.values())n+=price(a,set)
    best=Math.max(best,n)
  }
  return best
}
function audit(o,v){
  const {words,root}=solve(o)
  const all=words.map((word,index)=>({word,index}))
  assert.deepEqual(words[0],v.pool)
  const optimal=price(root,all)
  assert.equal(optimal,v.v)
  assert.deepEqual([...root.support],v.support)
  if(v.missing)return
  let node=root
  for(let j=0;j<=v.m;j++){
    const subset=all.filter(w=>w.word.slice(0,j)===v.actual.slice(0,j))
    const r=v.sequence[j]
    assert.equal(price(node,subset),r.v)
    node=node?.arcs.get(r.key)
    const sets=group(subset,w=>w.word[j])
    let q=0
    for(const set of sets.values())q+=price(node,set)
    assert.equal(q,r.q)
  }
}
function buttons(o,word,actions){
  const {steps}=replay(o,word,actions,false)
  assert(steps&&steps.length===actions.length)
  return steps.map(v=>v.keys)
}
function record(i,data){
  const tr=wide[i],policies=[],calls=[]
  for(const v of data.windows){
    const o=tr[v.t].observation
    audit(o,v)
    if(!v.v)continue
    const keys={}
    for(const [w,route]of Object.entries(v.policy))keys[w]=buttons(o,w,route.map(decode))
    const backup=v.backup?buttons(o,v.actual,v.backup.map(decode)):null
    policies.push({t:v.t,keys,backup})
  }
  for(const job of data.jobs)for(const c of job.calls)if(c.path){
    const {observation:o,decision:d}=tr[c.t]
    assert.equal(c.status==='live',c.path[0].join('/')===normalize(o,d))
    calls.push(buttons(o,'',c.path))
  }
  return {i,policies,calls}
}
for(const [i,data]of read('measure').entries()){
  if(i%4!==Number(process.argv[2]))continue
  console.log(JSON.stringify(record(i,data)))
}

import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {rows} from '../conditional_covers/inputs.mjs'
import {position,old} from '../horizon_reversal/positions.mjs'
import {graph} from '../conditional_covers/graph.mjs'
import {solver,prepare} from '../physical_sharing/reverse.mjs'
import {run} from './language.mjs'
import {reset} from './supply.mjs'
import {projection} from './rows.mjs'

const dir='research/dig_language/evidence'
const archive=gunzipSync(readFileSync('research/conditional_covers/evidence/graphs.jsonl.gz')).toString()
  .trim().split('\n').map(JSON.parse)
function check(i,{tree,sizes}){
  const a=archive[i]
  assert.deepEqual(sizes,a.sizes)
  assert.deepEqual(tree.map(l=>l.map(n=>n.id)),a.physical)
  assert.deepEqual(tree.slice(0,5).map(l=>l.map(n=>n.actions.map(a=>a.to))),a.raw)
  assert.deepEqual(tree.slice(0,5).map(l=>l.map(n=>n.actions.map(a=>a.key))),a.labels)
  assert.deepEqual(tree[5].map(n=>n.values.map(m=>m.toString(16))),a.term)
}

function measure(fn){
  const wall=performance.now(),t=process.threadCpuUsage()
  const value=fn()
  const {user,system}=process.threadCpuUsage(t)
  return [value,user+system,Math.round((performance.now()-wall)*1000)]
}

function build(pos,method){
  if(method==='old')return graph(pos,'keys',solver().query)
  // Cold conditional supply for every input, including repeats.
  reset()
  if(method==='words')return run(pos)
  const math=projection(pos,3),cheap=projection(pos,2)
  const gate=method==='three'?math.filter:(a,d,left)=>left?cheap.filter(a,d,left):math.filter(a,d,left)
  const data=run(pos,gate)
  data.gates=[math.stats,cheap.stats]
  return data
}

const zeros=process.argv.includes('--zeros')
const panelRows=zeros?['reference','partial'].flatMap(panel=>old(panel).filter(r=>!r.curve.at(-1)[1])):rows
const reverse=process.argv[2]==='--reverse',save=process.argv[2]==='--save'
assert(save||reverse||process.argv.length===2||(zeros&&process.argv.length===3))
const output=save?process.argv[3]:dir
const path=output+(zeros?'/zeros.jsonl':'/checks.jsonl')
const variants=['old','words','three','mixed']
const stats=[]
const [,setup,elapsed]=measure(prepare)
console.log('panel,index,method,cpu_us,wall_us')
console.log(['compile',-1,'all',setup,elapsed].join(','))
for(let t=0;t<panelRows.length;t++){
  const i=reverse?panelRows.length-1-t:t
  const {panel,i:j}=panelRows[i],pos=position(panel,j),line={panel,i:j}
  const order=variants.slice(i%4).concat(variants.slice(0,i%4))
  if(reverse)order.reverse()
  for(const k of order){
    const [data,cpu,wall]=measure(()=>build(pos,k))
    if(zeros)assert(data.tree.every(layer=>!layer.length))
    else check(i,data)
    console.log([panel,j,k,cpu,wall].join(','))
    const {stats,late,motion,gates}=data
    line[k]={stats,late,motion,gates}
  }
  stats[i]=JSON.stringify([panel,j,...variants.map(k=>line[k])])
}
const data=stats.join('\n')+'\n'
if(save){
  mkdirSync(output,{recursive:true})
  writeFileSync(path,data,{flag:'wx'})
}else assert(data===readFileSync(path,'utf8').replaceAll('\r\n','\n'),'different counters')
console.error('Verified',stats.length,'graphs x',variants.length,'methods')

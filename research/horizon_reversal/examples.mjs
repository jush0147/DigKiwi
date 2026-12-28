import assert from 'node:assert/strict'
import {join} from 'node:path'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {witness} from './witness.mjs'
import {solve,pop} from './solve.mjs'
import {position} from './positions.mjs'
import {study} from './policy.mjs'
import {A,B} from './enumerate.mjs'

const dir='research/horizon_reversal/evidence'
const save=process.argv[2]==='--save'?process.argv[3]:null
if(process.argv.length!==2)assert(save)
if(save)mkdirSync(save)
function output(name,content){
  if(save)writeFileSync(join(save,name),content,{flag:'wx'})
  else assert(readFileSync(join(dir,name),'utf8').replaceAll('\r\n','\n')===content,name)
  console.log(save?'Saved':'Verified',name)
}
const json=object=>JSON.stringify(object)+'\n'
const panels=readFileSync(join(dir,'panels.jsonl'),'utf8').trim().split('\n').map(JSON.parse)
const v=position('wide21',0)
const [half,ccw]=['2/2/6/-1','2/3/6/-1']
for(const u of 'JZ'){
  const e=study(u)
  for(const [tag,key] of [[A,half],[B,ccw]]){
    const item=e.cases[tag]
    // Compare the upper endpoint on every word with the DP. The
    // implementation must hit this endpoint separately at each k.
    for(const r of panels[0].rows){
      const {actions}=r.byU[u]
      const [score,,full]=actions[key]||[0,'0','0']
      assert.equal(item.upper[r.k-4],score*720/r.perU)
      const mask=BigInt('0x'+full)
      for(let i=0;i<720;i++){
        const j=BigInt(Math.floor(i*r.perU/720))
        assert.equal(+item.oracle[i]>=r.k,!!(mask>>j&1n))
      }
    }
    console.log(u,key,item.upper,item.totals,item.loss,item.locks)
  }
  if(e.guard6)console.log('Maximize six first',e.guard6.totals)
  output(u+'.json',json(e))
}

const proofs=[],series=[]
const j='IOTSZJL'.indexOf('J')
function test(v,h,k,keys){
  const low=solve(v,h.slice(0,k),'keys',true)
  const high=solve(v,h.slice(0,k),'gravity')
  const get=(r,key)=>r.slice(r.roots[key]?.win||0n,j)
  const clair=(r,key)=>r.slice(r.roots[key]?.full||0n,j)
  const scores={}
  for(const key of new Set([...Object.keys(low.roots),...Object.keys(high.roots)])){
    const score=pop(get(low,key))
    assert.equal(score,pop(get(high,key)))
    assert.equal(clair(low,key),clair(high,key))
    if(!score)continue
    scores[key]=score
    if(keys.includes(key)){
      const policy=witness(v,h,k,'J',low,key)
      assert.equal(Object.keys(policy.routes).length,score)
      proofs.push(policy)
    }
  }
  series.push({panel:v.panel,i:v.i,h,k,u:'J',scores,total:low.perU})
  console.log(v.panel,h,k,...keys.map(key=>scores[key]||0))
}
for(const x of '01234579'){
  const h=v.h.slice(0,7)+x+v.h[8]
  test(v,h,8,[half,ccw])
  assert(Object.keys(series.at(-1).scores).every(s=>s===half||s===ccw))
}
const board62=position('reference',183)
for(let k=6;k<=9;k++){
  test(board62,board62.h,k,['6/0/4/1','6/1/3/1'])
  const r=panels.find(r=>r.panel==='reference'&&r.i===183).rows[k-6]
  assert.deepEqual(series.at(-1).scores,Object.fromEntries(Object.entries(r.byU.J.actions).map(([k,v])=>[k,v[0]])))
}
output('examples.json',JSON.stringify(series,null,2)+'\n')
output('witness.jsonl',proofs.map(json).join(''))
console.log('Example trees, routes and locks',proofs.length,proofs.reduce((n,p)=>n+Object.keys(p.routes).length,0),proofs.reduce((n,p)=>n+p.locks,0))

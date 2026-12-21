import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {replay} from './motion.mjs'

const folder=process.argv[2]
const {panel,claims}=JSON.parse(readFileSync(0,'utf8'))
const read=name=>readFileSync(folder+'/'+name)
const direct=gunzipSync(read('trees.txt.gz')).toString().trim().split('\n')
const extra=JSON.parse(read('certificates.json'))
const stats=()=>({trees:0,paths:0,locks:0,keys:0,softDrops:0,maxKeys:0})
const check={direct:stats(),cover:stats(),witness:stats()}
const traces=[]
function verify(k,tree,pattern,straight,witness=false){
  const ct=straight?check.direct:witness?check.witness:check.cover
  const {o,words}=panel[k]
  const histories=new Map()
  ct.trees++
  let a=0,b=0,both=0
  for(const [w,moves] of Object.entries(tree)){
    assert(words.includes(w))
    const result=replay(o,w,moves.map(m=>m.split(',').map(Number)),straight)
    assert.equal(result.failed,undefined)
    if(!straight)assert(result.a&&result.b)
    ct.paths++
    a+=result.a
    b+=result.b
    both+=result.a*result.b
    const steps=result.steps
    for(let t=0;t<3;t++){
      const history=t+' '+w.slice(0,Number(pattern[t]))
      const keys=steps[t]?.keys??null
      if(histories.has(history))assert.deepEqual(histories.get(history),keys)
      else histories.set(history,keys)
    }
    traces.push({k,w,steps})
    for(const s of steps){
      ct.locks++
      ct.keys+=s.keys.length
      ct.softDrops+=s.keys.filter(x=>x==='SD').length
      ct.maxKeys=Math.max(ct.maxKeys,s.keys.length)
    }
  }
  return {a,b,both}
}
assert.equal(direct.length,24*Object.keys(claims).length)
for(let j=0;j<direct.length;j+=24){
  const tree={}
  const prefix=direct[j].split(' ').slice(0,4)
  const k=prefix.slice(0,2).join(',')
  for(const row of direct.slice(j,j+24)){
    const parts=row.split(' ')
    assert.deepEqual(parts.slice(0,4),prefix)
    tree[parts[4]]=parts.slice(5)
  }
  assert.deepEqual(Object.keys(tree),panel[k].words)
  const {a,b,both}=verify(k,tree,'012',true)
  assert.deepEqual([a,b],claims[prefix.join(',')])
  if(k==='27,73'&&a===24)assert.equal(both,20)
  delete claims[prefix.join(',')]
}
assert.equal(Object.keys(claims).length,0)
const info=JSON.parse(read('case.json'))
for(const [name,tree] of Object.entries(extra)){
  const oracle=name.startsWith('oracle'),width=name.startsWith('width')
  if(oracle){
    const expected=info.words.filter(w=>info.hypothetical_signal_1.includes(w)===(name==='oracle1'))
    assert.deepEqual(Object.keys(tree),expected)
  }else if(width){
    assert.equal(Object.keys(tree).length,info.strict_width[name.at(-1)])
    for(const [w,seq] of Object.entries(tree)){
      const n=2-[...w.slice(0,2)].filter(p=>'IZ'.includes(p)).length
      const choice=n===2&&name!=='width1'?'6,0,6,1':n===0&&name==='width3'?'6,0,4,1':'0,0,4,1'
      assert.deepEqual(seq.slice(0,3),['2,3,6,-1','5,1,5,-1',choice])
    }
    assert.equal(new Set(Object.values(tree).map(ms=>ms.slice(0,3).join(' '))).size,Number(name.at(-1)))
  }else assert.equal(Object.keys(tree).length,info.joint_exact_and_relaxed[name][0])
  verify('27,73',tree,oracle?'012':width?'002':name,false)
}
assert.deepEqual(Object.keys(extra).sort(),[...Object.keys(info.joint_exact_and_relaxed),'width1','width2','width3','oracle0','oracle1'].sort())
const expected=new Set()
for(const row of read('playable.txt').toString().trim().split('\n')){
  const [a,b,c,m]=row.split(' ')
  for(const [j,w] of info.words.entries())if((Number(m)>>j)&1)expected.add([w,a,b,c].join(' '))
}
assert.equal(expected.size,info.witnessed_word_prefix_pairs)
for(const row of read('playable-routes.txt').toString().trim().split('\n')){
  const [i,t,w,...moves]=row.split(' ')
  assert(expected.delete([w,...moves.slice(0,3)].join(' ')))
  verify([i,t].join(','),{[w]:moves},'333',false,true)
}
assert.equal(expected.size,0)
process.stdout.write(JSON.stringify({check,traces}))

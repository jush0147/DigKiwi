// Compare complete ordered landing pairs on every distinct #364 target.
// The two algorithms share the lock primitive and the legal movement test.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {begin,moves,legal,id,key} from '../return_path/paths.mjs'
import {normalize,mass} from '../exit_control/paths.mjs'
import {decode,route} from './decoder.mjs'
import {replay} from '../attainable/motion.mjs'

function forward(m,targets){
  const {z,root,first}=m
  const answers=new Map([...targets.keys()].map(k=>[k,[]]))
  let tests=0
  for(const a of first)for(const b of moves(z,a)){
    tests++
    const bucket=answers.get(key(b))
    if(bucket&&legal(z,root,a)&&legal(z,a,b))bucket.push(route(a,b))
  }
  return {answers,tests}
}
const rows=[],proofs=[]
let win=0,tForward=0,tInverse=0,orig=0,inverse=0
for(let i=0;i<64;i++){
  const read=s=>gunzipSync(readFileSync(new URL('../return_path/blind/'+String(i).padStart(2,'0')+s,import.meta.url))).toString()
  const game=read('.jsonl.gz').trim().split('\n').map(JSON.parse)
  const [log]=JSON.parse(read('.json.gz'))
  for(const [t,e] of log.entries()){
    if(!e)continue
    const {observation:o,decision:w}=game[t]
    const m=begin(o,w),{z,a}=m
    const second=[...moves(z,a)]
    const targets=new Map()
    for(const d of e.second){
      const b=second.find(v=>id(v.step)===normalize(m.obs[0],d))
      targets.set(key(b),{a:b.a,r:b.r,g:b.g,d:b.d})
    }
    const time=performance.now()
    const {answers,tests}=forward(m,targets)
    const mid=performance.now()
    const got=[...targets.values()].map(b=>decode(z,b))
    const end=performance.now()
    tForward+=mid-time
    tInverse+=end-mid
    orig+=tests
    win++
    let j=0
    for(const [tag,b]of targets){
      const r=got[j++]
      assert.deepEqual(r.paths,answers.get(tag).sort())
      assert(r.paths.length>0)
      const firsts=new Set(r.paths.map(s=>s.split(' ')[0]))
      const c=(mass(z.a)+8-b.d-mass(b.a))/10
      rows.push([i,t,tag,c,b.d,r.projected,r.tested,r.paths.length,firsts.size])
      inverse+=r.tested
      const paths=r.paths.map(s=>{
        const route=s.split(' ').map(k=>k.split('/').map(Number))
        const {steps}=replay(o,'',route,false)
        assert(steps&&steps.every(v=>v.keys.length<=40))
        assert.deepEqual(steps[1].cap,b.a.filter(Boolean))
        assert.equal(steps[0].digs+steps[1].digs,b.d)
        return steps.map(v=>[v.piece,v.keys,v.cells,v.cap])
      })
      proofs.push([i,t,tag,paths])
    }
  }
}
console.error({windows:win,endpoints:rows.length,forward_ms:tForward,inverse_ms:tInverse,orig,inverse})
console.log(JSON.stringify({rows,proofs}))

import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {moves,legal,key,witness} from './paths.mjs'
import {matrix} from '../exit_control/paths.mjs'
import {replay} from '../attainable/motion.mjs'
function example(t){
  const o=JSON.parse(gunzipSync(readFileSync(new URL('../exit_control/blind/00.jsonl.gz',import.meta.url))).toString().split('\n')[t]).observation
  const z=matrix(o),root={...z,d:0,t:0}
  const ends=new Map()
  for(const a of moves(z,root)){
    if(!legal(z,root,a))continue
    for(const b of moves(z,a)){
      if(!legal(z,a,b))continue
      const k=key(b)
      if(!ends.has(k))ends.set(k,[])
      ends.get(k).push([a,b])
    }
  }
  const selected=[]
  for(const [k,options]of ends){
    if(t===2&&k!=='0/9/Z/237/61/13')continue
    const choices=t===2?options:options.filter(([a])=>['2,0,3,0','2,2,3,0'].includes(a.step.join()))
    if(choices.length<2)continue
    const paths=choices.map(([a,b])=>{
      const route=[a.step,b.step]
      const {steps}=replay(o,'',route,false)
      assert.deepEqual(steps.map(s=>s.keys),witness(o,route))
      assert.deepEqual(steps[1].cap,b.a)
      return {route,steps}
    })
    selected.push({endpoint:k,paths})
  }
  if(t===2)assert(selected.length===1&&selected[0].paths.length===4)
  else assert(selected.length===3&&selected.every(v=>v.paths.length===2))
  return {o,selected}
}
console.log(JSON.stringify([example(2),example(100)],null,2))

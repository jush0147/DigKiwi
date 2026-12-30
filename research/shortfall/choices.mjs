import {flux} from '../separate/archive.mjs'
import {moves,legal,key,id} from '../return_path/paths.mjs'
import {matrix,mass,normalize,witness} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'

function candidates(t){
  const o=flux[t].observation,z=matrix(o)
  const start={...z,d:0,t:0}
  const old=flux.slice(t,t+2).map(v=>normalize(v.observation,v.decision)).join(' ')
  const options=new Map()
  let ref
  for(const a of moves(z,start))if(legal(z,start,a)){
    for(const b of moves(z,a)){
      const orig=[id(a.step),id(b.step)].join(' ')===old
      const pass=b.d>=1&&mass(b.a)<=mass(z.a)
      if((!orig&&!pass)||!legal(z,a,b))continue
      const steps=[a.step,b.step]
      const v={steps,first:key(a),end:key(b),keys:witness(o,steps)}
      if(orig){assert(!pass);ref=v}
      if(pass&&!options.has(key(b)))options.set(key(b),v)
    }
  }
  assert(ref&&options.size>0)
  const arms=[ref,...options.values()]
  assert(arms.slice(1).every(a=>a.first!==ref.first))
  return {t,o,pool:z.pool,arms}
}
export const roots=[88,100,114,133].map(candidates)
if(import.meta.filename===process.argv[1])console.log(JSON.stringify(roots,null,2))

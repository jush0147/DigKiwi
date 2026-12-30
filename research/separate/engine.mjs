// Window selection uses no future. The newly revealed preview can change a choice,
// but cannot change the available pieces or movement in this two-lock tree.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {matrix,mass} from '../exit_control/paths.mjs'
import {moves,legal,key,id} from '../return_path/paths.mjs'

export function *roots(start=0,end=64) {
  for(let i=start;i<end;i++){
    const file=new URL('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz',import.meta.url)
    for(const line of gunzipSync(readFileSync(file)).toString().trim().split('\n')){
      const {observation:o}=JSON.parse(line)
      if(!o||!o.hold||o.garbage_rows!==9||o.remaining<12||o.locked>238)continue
      const z=matrix(o)
      if(z.pool.length<2)continue
      const root={...z,d:0,t:0}
      yield {i,t:o.locked,o,z,root}
    }
  }
}
export function actions({z,root}){
  const seen=new Map(),firstIDs=new Map()
  let locks=0
  for(const a of moves(z,root)){
    if(!legal(z,root,a))continue
    locks++
    if(!seen.has(key(a)))seen.set(key(a),{...a,index:seen.size})
    firstIDs.set(id(a.step),seen.get(key(a)).index)
  }
  const first=[...seen.values()]
  for(const a of first){
    a.c=(mass(z.a)+4-a.d-mass(a.a))/10
  }
  return {first,locks,firstIDs}
}

export function complete({z},first){
  const ends=new Map()
  let tested=0,count=0
  for(const [j,a]of first.entries()){
    for(const b of moves(z,a)){
      tested++
      if(!legal(z,a,b))continue
      count++
      const k=key(b)
      if(!ends.has(k))ends.set(k,{d:b.d,via:[]})
      const v=ends.get(k).via
      if(v.at(-1)!==j)v.push(j)
    }
  }
  return {ends,tested,count}
}

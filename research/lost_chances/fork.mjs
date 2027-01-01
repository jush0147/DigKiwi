// Reachable lower certificates for the I fork. Retain every winning
// second placement, even if another covers strictly more outcomes.
import {solve,solution,types,decode} from './solve.mjs'
import {replay} from '../attainable/motion.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'

const tr=JSON.parse(gunzipSync(readFileSync('blind/wide.jsonl.gz')).toString().split('\n',1)[0])
const {root,words}=solve(tr[138].observation)
const w=words.indexOf('ZO'),o=tr[139].observation
const n=root.arcs.get(26368)
const paths={}
for(const key of [640,674]){
  const a=n.arcs.get(key)
  const second={}
  for(const [other,b]of a.arcs){
    const wins={}
    for(const [c,p]of [...types].entries()){
      const path=solution(b,w,c)?.slice(1)
      if(!path)continue
      const keys=replay(o,'O'+p,path.map(decode),false).steps.map(v=>v.keys)
      assert(path[0]===key&&path[1]===other&&keys.every(r=>r.length<=40))
      wins[p]={keys,path}
    }
    if(Object.keys(wins).length)second[other]=wins
  }
  paths[key]=second
}
console.log(JSON.stringify({o,paths},null,1))

// An implementation experiment on archived windows. Reject an intersection
// immediately if it is empty on the first *hypothetical* reveal.
import {query} from './query.mjs'
import {begin,returns,witness} from './paths.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'

export function guard(o,w,ask) {
  const m=begin(o,w)
  if(!m)return {calls:[],offers:[],take:-1}
  const calls=ask([m.obs[0]])
  if(!returns(m,calls)?.choices.length)return {calls,offers:[],take:-1}
  calls.push(...ask(m.obs.slice(1)))
  const r=returns(m,calls), offers=[]
  let take=-1,best=0
  for(const {x,paths}of r?.choices??[]){
    const keys=witness(o,[x.step])[0]
    const lookup=paths.map(s=>witness(o,[x.step,s])[1])
    const delta=lookup.map((k,j)=>w.inputs.length+calls[j].inputs.length-keys.length-k.length)
    const low=Math.min(...delta)
    if(low>best){take=offers.length;best=low}
    offers.push({step:x.step,paths,keys,lookup,delta})
  }
  return {calls,offers,take}
}
if(process.argv[1]===import.meta.filename){
  const [dir,name,host]=process.argv.slice(2)
  const read=s=>gunzipSync(readFileSync(dir+'/'+name+s)).toString()
  const rows=read('.jsonl.gz').trim().split('\n').map(JSON.parse)
  const [log]=JSON.parse(read('.json.gz'))
  const out=[]
  for(const [t,f] of log.entries()){
    if(!f)continue
    const {observation:o,decision:w}=rows[t]
    const start=performance.now()
    const {calls,offers,take}=guard(o,w,b=>query(host,b))
    const ms=performance.now()-start
    assert.deepEqual(calls,f.second.slice(0,calls.length))
    assert.deepEqual(offers,f.offers.map(({reply,leaves,profile,...other})=>other))
    assert.equal(take,f.take)
    out.push({t,ms,calls:calls.length})
  }
  console.log(JSON.stringify(out))
}

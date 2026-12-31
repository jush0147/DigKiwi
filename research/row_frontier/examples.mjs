// All five sources, landings and dig targets are known at the root.
// Dummy refill holes in replay stay below the visible targets.
import {replay} from '../attainable/motion.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const results=[]
for(const line of readFileSync(0,'utf8').trim().split('\n')){
  const {game,t,o,target,options}=JSON.parse(line)
  const ok=[]
  for(const route of options){
    const {steps}=replay(o,'',route,false)
    if(!steps)continue
    assert.equal(steps.reduce((a,s)=>a+s.digs,0),target-1)
    ok.push({route,steps})
  }
  results.push({game,t,o,target,paths:options.length,played:ok.length,example:ok[0]??null})
}
console.log(JSON.stringify(results,null,2))

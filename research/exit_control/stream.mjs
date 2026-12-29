import {readFileSync} from 'node:fs'
import {policy} from './rule.mjs'

let fork=null
const clocks=[]
for(const [o,w] of JSON.parse(readFileSync(0))){
  const start=performance.now()
  fork=policy(o,w)
  clocks.push(performance.now()-start)
  if(fork)break
}
console.log(JSON.stringify({fork,clocks}))

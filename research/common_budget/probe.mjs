// Offline query. The caller supplies the public 7-bag remainder after
// Next-5, resetting to all seven types at the start of a bag.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {types} from '../last_source/solver.mjs'
import {complete} from './routes.mjs'
import {search} from './search.mjs'

const raw=JSON.parse(readFileSync(0,'utf8'))
const {a,g,h,held,ready,last}=raw
assert(Number.isInteger(g)&&g>=5&&g<=9)
assert(Array.isArray(a)&&a.length+g<=20&&a.every(x=>Number.isInteger(x)&&x>0&&x<1023))
assert(typeof h==='string'&&/^\d{5,7}$/.test(h)&&h.length<=g&&!/(.)\1/.test(h))
assert(typeof held==='string'&&held.length===1&&types.includes(held))
assert(typeof ready==='string'&&ready.length===6&&[...ready].every(p=>types.includes(p)))
assert(typeof last==='string'&&last.length&&new Set(last).size===last.length)
assert([...last].every(p=>types.includes(p)))
const seen=ready.slice(6-(7-last.length))
assert.equal(new Set(seen+last).size,7)
const obs={a,g,h,held,ready,last:[...types].filter(p=>last.includes(p)).join('')}
const limit=Number(process.argv[2]??256)
assert(Number.isSafeInteger(limit)&&limit>=1)
const r=search(obs,{method:'two',limit,proof:true})
const plans=[]
if(r.pick){
  for(const x of obs.last){
    const flag=1<<types.indexOf(x)
    if(!(r.arms[r.pick]&flag))continue
    const w=r.witnesses.find(v=>v.path[0]===r.pick&&(v.mask&flag))
    const line=complete(obs,w.path,x)
    assert(line)
    if(plans.length)assert.deepEqual(plans[0].steps[0],line.steps[0])
    plans.push(line)
  }
}
assert.equal(plans.length,r.best)
console.log(JSON.stringify({finished:!r.stopped,first:r.pick,covered:plans.map(p=>p.x).join(''),
  inputs:plans[0]?.steps[0].keys??null,plans,work:r.stats},null,2))

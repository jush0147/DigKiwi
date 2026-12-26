// Determine controls from the public observation only. Later pieces do not
// enter any of the three moves. A dummy residual order populates previews.
import {readFileSync} from 'node:fs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const {o,m}=JSON.parse(readFileSync(0))
const keys=m.options.map(c=>{
  const route=[...m.prefix,c].map(v=>v.split(',').map(Number))
  const {steps}=replay(o,m.bag,route,false)
  assert.equal(steps.length,3)
  return steps.map(s=>s.keys)
})
assert.deepEqual(keys[0].slice(0,2),keys[1].slice(0,2))
console.log(JSON.stringify(keys))

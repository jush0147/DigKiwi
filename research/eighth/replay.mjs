import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
for (const [o,extra,tokens] of JSON.parse(readFileSync(0,'utf8'))) {
  const path=tokens.map(s=>s.split(',').map(Number))
  const {steps}=replay(o,extra,path,false)
  assert.equal(steps.length,path.length)
  console.log(JSON.stringify(steps))
}

// Only for post hoc finite-game diagnostics. Shortening the level can change refill.
import {readFileSync} from 'node:fs'
import {enumerate} from './paths.mjs'
import {evaluate} from './solve.mjs'
for(const z of JSON.parse(readFileSync(0,'utf8'))){
  const o={...z,remaining:z.garbage_rows+2}
  const {bag,items}=enumerate(o)
  const {head,unit}=evaluate(o)
  console.log(JSON.stringify({bag,items,head,unit}))
}

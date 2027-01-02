import {samples} from '../exit_fibers/source.mjs'
import {enumerate} from '../cover_stop/paths.mjs'
import {evaluate} from './evaluate.mjs'
import assert from 'node:assert/strict'

const [source,id,at]=process.argv.slice(2)
const i=Number(id)
const o=[...samples(i,'../'+source+'/blind')].find(o=>o.locked===Number(at))
assert(o)
const {items,bag,paths}=enumerate(o)
const trace=[],result=evaluate(o,trace)
console.log(JSON.stringify({source,i,o,result,trace,items,bag,paths}))

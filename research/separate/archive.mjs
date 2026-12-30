import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
const lines=path=>gunzipSync(readFileSync(new URL(path,import.meta.url))).toString().trim().split('\n').map(JSON.parse)
const flux=lines('../flux/evidence/15818451016100473251.jsonl.gz').filter(v=>v.selected).map(v=>{
  const {turn:locked,cur:current,q:next,g:garbage_rows,rows,hold,remaining}=v
  const [piece,row,column,rotation]=v.selected
  return {observation:{locked,current,next,garbage_rows,rows,hold,remaining},decision:{piece,row,column,rotation}}
})
assert.equal(flux.length,159)
export {lines,flux}

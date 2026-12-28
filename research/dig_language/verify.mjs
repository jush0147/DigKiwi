// Check the supply compiler on every non-empty bag mask, including
// singleton tails. Test literal words with all overlaps across a reset.
import {types} from '../last_source/solver.mjs'
import {supply,reset} from './supply.mjs'
import assert from 'node:assert/strict'
let total=0
for(let mask=1;mask<128;mask++){
  const {seen,current,all}=supply(mask)
  let bit=1n
  function draw(s,left){
    if(s.length<6){
      for(const p of left||types)draw(s+p,(left||types).replace(p,''))
      return
    }
    const counts=Array(7).fill(0)
    for(let j=0;j<6;j++){
      const c=types.indexOf(s[j])
      counts[c]++
      for(let p=0;p<7;p++){
        assert.equal(Boolean(current[j][p]&bit),p===c)
        assert(counts[p]<=2)
        for(let n=0;n<=3;n++)assert.equal(Boolean(seen[j][p][n]&bit),counts[p]>=n)
      }
    }
    total++
    bit<<=1n
  }
  draw('',[...types].filter((p,j)=>mask>>j&1).join(''))
  assert.equal(all,bit-1n)
  reset()
}
console.log('Checked every source and threshold on',total,'words across all 127 masks')

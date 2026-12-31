// Entry depends on the placed piece and earlier placements. Swapping also
// needs the current piece to spawn and one possibly extra input.
import {createReadStream,readFileSync} from 'node:fs'
import {createInterface} from 'node:readline'
import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
import {spawn} from '../../deploy/physics.mjs'

const {o}=JSON.parse(readFileSync('../o_choice/results/roots.json'))[3]
const types='IOTSZJL'
const bags=[]
function perm(s){
  if(s.length===7)bags.push(s)
  for(const c of types)if(!s.includes(c))perm(s+c)
}
perm('')
let passed=0,failed=0,max=0
for await(const line of createInterface({input:createReadStream(process.argv[2])})){
  const [path,mask]=JSON.parse(line)
  const bag=bags[BigInt(mask).toString(2).length-1]
  let steps
  try{
    steps=replay(o,'L'+bag,path,false).steps
  }catch(e){
    assert.match(e.message,/obstructed spawn|unobservable lock|would cross deadline/)
  }
  if(!steps||steps.some(s=>s.cap.length>8)){
    failed++
    console.log('null')
    continue
  }
  const keys=steps.map(v=>v.keys.filter(k=>k!=='Hold'))
  for(const input of keys)max=Math.max(max,input.length+1)
  assert(max<=40)
  passed++
  console.log(JSON.stringify(keys))
}
// Every prior accepted cap has height at most 8, garbage at most 9.
for(const p of types)spawn(Array.from({length:20},(_,i)=>i<17?1023:0),p)
console.error({passed,failed,max})

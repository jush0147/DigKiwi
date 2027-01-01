// Public observations only. One timing-independent record per query.
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {evaluate} from './solve.mjs'
export function run(o){
  const joint=evaluate(o),choice=evaluate(o,'choose')
  const values=Object.fromEntries(joint.head)
  const best=Math.max(0,...joint.head.map(([k,v])=>v[2]))
  assert.equal(choice.unit,joint.unit)
  assert.equal(choice.move===null, best===0)
  if(best)assert.equal(values[choice.move][2],best)
  const before=Object.fromEntries([...choice.head,...choice.refined])
  for(const [k,v]of joint.head){
    const a=before[k]
    assert(v[0]===a[0]&&v[1]===a[1])
    assert(v[0]<=v[1]&&v[1]<=a[2]&&a[2]<=v[2]&&v[2]<=a[3])
  }
  for(const [k,a]of Object.entries(before))if(!values[k])assert.equal(a[2],0)
  return {joint,choice}
}
if(import.meta.filename===process.argv[1]){
  const games=JSON.parse(readFileSync(0,'utf8'))
  console.log(JSON.stringify(games.map(run)))
}

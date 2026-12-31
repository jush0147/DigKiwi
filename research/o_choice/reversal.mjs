// The first seven locks are identical for every new bag. The first three
// new letters are then visible. Only the first two are needed for the plan.
import {readFileSync} from 'node:fs'
import {types} from '../last_source/solver.mjs'
import {replay} from '../attainable/motion.mjs'
import {solve} from './solve.mjs'
import assert from 'node:assert/strict'
const root=JSON.parse(readFileSync('results/roots.json'))[3]
const {o}=root
const prefix=[[1,0,7,1],[4,1,1,-1],[5,1,0,-1],[4,1,5,-1],[3,1,3,-1],[0,1,9,0],[6,2,0,-1]]
const enter=p=>[types.indexOf(p),p==='L'?2:1,6,-1]
function tail(pair){
  const other=[...pair].find(p=>p!=='O'&&p!=='S')
  if(other)return [[2,3,4,-1],enter(other)]
  return [...(pair==='OS'?[[1,0,0,1]]:[]),[3,1,4,-1],enter('T')]
}
function run(bag,route){
  const {steps}=replay(o,'L'+bag,route,false)
  assert(steps&&steps.every(v=>v.keys.length<=40))
  return {bag,route,steps}
}
const fast=Object.entries(solve(o,{witness:true}).proofs).find(([k])=>k.startsWith('6:'))[1].L
const sprint=run(types,fast.map(s=>s.split('/').map(Number)))
const tests=[]
const actions=new Map()
for(const x of types)for(const y of types)for(const z of types){
  if(new Set(x+y+z).size!==3)continue
  const pair=x+y
  const bag=pair+z+[...types].filter(p=>!(pair+z).includes(p)).join('')
  const test=run(bag,[...prefix,...tail(pair)])
  for(const [j,step]of test.steps.entries()){
    // Compare decisions whenever the relevant source prefix agrees.
    const key=j+'/'+bag.slice(0,j<7?0:j===9?3:2)
    if(actions.has(key))assert.deepEqual(actions.get(key),step.keys)
    actions.set(key,step.keys)
  }
  tests.push({pair,...test})
}
console.log(JSON.stringify({sprint,tests}))

// Two historical positions. Test movements at the same target cells, separately from supply.
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {lines} from '../separate/archive.mjs'
import {replay} from '../attainable/motion.mjs'
import {matrix,enumerate} from '../exit_control/paths.mjs'
import {cells,spawn,move,plan,predict} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}

const src=JSON.parse(readFileSync('../lifeline/results/source.json'))
const o=src.obs[23]
assert.equal(o.locked,137)
const t=[2,2,1,1]
const ids=[t,[3,0,7,1],[4,0,3,2],[2,1,6,1],[3,1,1,-1]]
const {steps}=replay(o,src.q.slice(29),ids,false)
assert.equal(steps.length,5)
const first=predict(o,plan(o,{piece:'T',action:'play',rotation:2,column:1,row:9,inputs:steps[0].keys}))
const branch={...src.obs[24],rows:first.expected.map((m,i)=>m??src.obs[24].rows[i])}
assert.deepEqual(branch.rows.slice(9,12),[1017,61,15])
const z=matrix(branch)
const short=enumerate(z,1,3,{budget:1000000})
assert.deepEqual(short.found,[])
const check=enumerate(z,1,4,{budget:1000000})
assert.equal(check.found[0].d,1)

// The fifth candidate in the rotation table is never needed. The third gets blocked by T.
const record=lines('../return_path/blind/00.jsonl.gz')
const prev=record[109],next=record[110]
for(const [a,b] of [[prev,next],[next,record[111]]]){
  const v=predict(a.observation,plan(a.observation,a.decision))
  assert.deepEqual(v.expected,b.observation.rows)
}
function rotate(rows) {
  const o={rows},inputs=next.decision.inputs
  let p=spawn(rows,'Z')
  assert.equal(inputs.at(-2),'CW')
  for(const k of inputs.slice(0,-2))p=move(o,p,k)
  const tests=rules.minos.Z.kicks['>1'].map(([dy,dx])=>{
    const v={...p,r:1,y:p.y+dy,x:p.x+dx}
    const blocked=cells(v).filter(([y,x])=>y<0||x<0||x>=10||(rows[y]>>x&1))
    return {dy,dx,blocked}
  })
  const index=tests.findIndex(v=>!v.blocked.length)
  const r=move(o,p,'CW')
  assert.equal(r.y,p.y+tests[index].dy)
  assert.equal(r.x,p.x+tests[index].dx)
  return {p,tests,kick:index+1,cells:cells(move(o,r,'HD'))}
}
const before=rotate(prev.observation.rows),after=rotate(next.observation.rows)
assert.equal(before.kick,3)
assert.equal(after.kick,4)
assert.deepEqual(after.tests[2].blocked,[[11,7]])
console.log(JSON.stringify({ids,steps,branch,short,check,before,after,inputs:next.decision.inputs},null,2))

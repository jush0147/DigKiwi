// Verify the public seam. The old game is not being relabelled as a new seed.
import {flux} from '../separate/archive.mjs'
import {readFileSync} from 'node:fs'
import {plan,afterHold,cells,move,predict,spawn} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'
const r=JSON.parse(readFileSync('results/source.json'))
const old=readFileSync('../flux/evidence/159.tsv','utf8').trim().split('\n').slice(1)
const obs=[...flux.slice(0,114).map(v=>v.observation),...r.obs]
assert.deepEqual(flux[114].observation,r.obs[0])
const lines=['lock\tsource\tcleared_before\tvisible_garbage\thold\tcurrent\tnext5\tpiece\tmin_row\tmin_col\trotation\tkeys\tcleared_after\trows_before_bottom_up']
let stream=obs[0].current+obs[0].next.join('')
const holes=[]
for(const [j,o] of obs.entries()){
  assert(o.locked===j&&o.next.length===5)
  const keys=j<114?old[j].split('\t')[10].split(' '):r.trace[j-114]
  const p=keys.reduce((p,k)=>move(o,p,k),spawn(o.rows,o.current))
  const row=Math.min(...cells(p).map(c=>c[0])),column=Math.min(...cells(p).map(c=>c[1]))
  const d=j<114?flux[j].decision:{piece:p.piece,rotation:p.r,row,column}
  const checked=plan(o,{...d,action:'play',inputs:keys})
  const b=predict(o,checked),a=afterHold(o,keys[0]==='Hold')
  assert.equal(p.piece,a.piece)
  for(let y=0;y<o.garbage_rows;y++){
    const i=100-o.remaining+y,h=Math.log2(o.rows[o.garbage_rows-y-1]^1023)
    assert(Number.isInteger(h))
    holes[i]??=h
    assert.equal(holes[i],h)
  }
  if(j+1<obs.length){
    const next=obs[j+1]
    assert.equal(next.remaining,b.remaining)
    assert.equal(next.garbage_rows,b.garbage_rows)
    for(const [k,x]of b.expected.entries())if(x!==null)assert.equal(x,next.rows[k])
    assert.equal(next.hold,a.hold)
    const queue=a.queue.join('')
    assert.equal((next.current+next.next.join('')).slice(0,queue.length),queue)
    stream+=next.next.slice(queue.length-6).join('')
  }else assert.equal(b.remaining,0)
  lines.push([j+1,j<114?'Flux-history':'Wide-conditional',100-o.remaining,o.garbage_rows,
    o.hold??'-',o.current,o.next.join(''),p.piece,row,column,p.r,keys.join(' '),100-b.remaining,o.rows.join(',')].join('\t'))
}
assert.equal(lines.length,161)
assert.equal(holes.length,100)
assert(holes.every((h,i)=>!i||h!==holes[i-1]))
assert.equal(stream.length,166)
for(let j=0;j<stream.length;j+=7){
  const bag=stream.slice(j,j+7)
  assert.equal(new Set(bag).size,bag.length)
}
console.log(lines.join('\n'))

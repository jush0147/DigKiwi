// Verify the 32 archived visitation trajectories, separately from the search proofs.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {afterHold,plan,predict} from '../../deploy/physics.mjs'
const dir=process.argv[2],seeds=JSON.parse(readFileSync(dir+'/draw.json')).seeds
let locks=0,keys=0
for(const [i,seed] of seeds.entries()){
  const tape=gunzipSync(readFileSync(dir+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(s=>JSON.parse(s))
  const end=tape.pop()
  assert.equal(end.seed,seed)
  assert.equal(tape.length,end.pieces)
  for(const [t,{observation:o,decision:d}] of tape.entries()){
    const post=predict(o,plan(o,d)),a=afterHold(o,d.inputs[0]==='Hold')
    assert.equal(a.piece,d.piece)
    assert.equal(post.locked,t+1)
    locks++;keys+=d.inputs.length
    if(t+1===tape.length){assert.equal(100-post.remaining,end.cleared);continue}
    const n=tape[t+1].observation
    for(const field of ['locked','garbage_rows','remaining'])assert.equal(n[field],post[field])
    for(const [j,r] of post.expected.entries())if(r!==null)assert.equal(n.rows[j],r)
    assert.equal(n.hold,a.hold)
    assert.deepEqual([n.current,...n.next].slice(0,a.queue.length),a.queue)
  }
}
const result={games:seeds.length,locks,keys,mismatches:0}
writeFileSync(dir+'/host.json',JSON.stringify(result,null,2)+'\n')
console.log(result)

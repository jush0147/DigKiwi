// Cross-check the conditional host using JS movement and refill rules.
// Append each newly revealed row or piece at its own stream index.
import { createInterface } from 'node:readline'
import assert from 'node:assert/strict'
import { move, spawn, predict, afterHold } from '../../deploy/physics.mjs'

function track(values, index, incoming) {
  if (index === values.length) values.push(incoming)
  assert.equal(values[index], incoming)
}
for await (const line of createInterface({input:process.stdin})) {
  const {root,actions,grid} = JSON.parse(line)
  const pieces = [[],[]], holes = [[],[]]
  let checked=0
  for (const [j,pair] of grid.entries()) {
    const q=pieces[j>>1], h=holes[j%2]
    for (const [branch,turns] of pair.entries()) {
      let o=root, keys=actions[branch]
      function observe() {
        assert.ok(o.hold)
        assert.equal(o.next.length,5)
        for (const [i,p] of [o.current,...o.next].entries()) track(q,o.locked-root.locked+i,p)
        for (let i=0;i<o.garbage_rows;i++) {
          const pos=root.remaining-o.remaining+i, row=o.rows[o.garbage_rows-1-i]
          assert.ok(row>=0 && row<1023 && ((1023^row)&((1023^row)-1))===0)
          track(h,pos,row)
          if (pos>0) assert.notEqual(h[pos-1],row)
        }
      }
      observe()
      for (const [next,gain,inputs] of turns) {
        let p=spawn(o.rows,o.current)
        assert.equal(keys.at(-1),'HD')
        for (const [n,k] of keys.entries()) {
          assert.ok(k!=='Hold' || n===0)
          assert.ok(k!=='HD' || n===keys.length-1)
          p=move(o,p,k)
        }
        const {expected,remaining,locked,garbage_rows}=predict(o,p)
        const {hold,queue}=afterHold(o,keys[0]==='Hold')
        assert.equal(gain,root.remaining-remaining)
        assert.deepEqual([next.current,...next.next.slice(0,4)],queue)
        assert.deepEqual([next.remaining,next.locked,next.garbage_rows,next.hold],
                         [remaining,locked,garbage_rows,hold])
        assert.deepEqual(next.rows,expected.map((r,i)=>r??next.rows[i]))
        o=next
        observe()
        keys=inputs
        checked++
      }
    }
  }
  for (const q of pieces) {
    let bag=new Set()
    for (const [i,c] of q.entries()) {
      if ((root.locked+1+i)%7===0) bag=new Set()
      assert.ok('IOTSZJL'.includes(c) && !bag.has(c))
      bag.add(c)
    }
  }
  console.log(checked)
}

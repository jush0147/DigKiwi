// Independent key-path replay of the offline one-move interventions.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { move, spawn, predict, afterHold } from '../../deploy/physics.mjs'

let locks = 0
for (const line of gunzipSync(readFileSync(process.argv[2])).toString().trim().split('\n')) {
  for (const {path} of JSON.parse(line)) {
    for (const [i, [o, keys, left]] of path.entries()) {
      assert.equal(keys.at(-1),'HD')
      let p = spawn(o.rows, o.current)
      for (const key of keys) p = move(o,p,key)
      const v = predict(o,p)
      assert.equal(v.remaining,left)
      const next = path[i+1]?.[0]
      if (next) {
        const future = afterHold(o,keys[0]==='Hold')
        assert.equal(next.hold,future.hold)
        assert.deepEqual([next.current,...next.next].slice(0,future.queue.length),future.queue)
        assert.equal(next.garbage_rows,v.garbage_rows)
        assert.equal(next.locked,v.locked)
        assert.equal(next.remaining,v.remaining)
        v.expected.forEach((row,k) => {
          if (row!==null) assert.equal(next.rows[k],row)
          else {
            assert.equal(next.rows[k].toString(2).replaceAll('0','').length,9)
            assert.notEqual(next.rows[k],next.rows[k+1])
          }
        })
      }
      locks++
    }
  }
}
console.log('Checked fork locks',locks)

// Post hoc offline continuations. The simulator reconstructs the source
// stream once. The decision child receives only the current public spawn.
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import assert from 'node:assert/strict'
import { isDeepStrictEqual } from 'node:util'
import { move, spawn as active, predict, plan, afterHold } from '../../deploy/physics.mjs'

// Derived from ../sprint3/fork.mjs. Only the simulator can access the trace.
const arm=process.argv[2]
assert.ok(arm==='wide')
const bot = process.argv[3] && spawn(process.argv[3], ['--strategy',arm])
const responses = bot && createInterface({input:bot.stdout})[Symbol.asyncIterator]()
try {
  for await (const line of createInterface({input:process.stdin})) {
    const {wide,path,horizon,replay} = JSON.parse(line)
    const holes = []
    // Reconstruct consecutive draws, including the extra one on empty Hold.
    const draws=[]
    for (const o of wide) {
      const offset=o.locked+Number(!!o.hold)
      for (const [i,c] of [o.current,...o.next].entries()) {
        if (draws.length>offset+i) assert.equal(draws[offset+i],c)
        else {
          assert.equal(draws.length,offset+i)
          draws.push(c)
        }
      }
    }
    for (const o of wide) {
      const d = 100-o.remaining
      for (let j=0;j<o.garbage_rows;j++) {
        const row = o.rows[o.garbage_rows-1-j]
        if (holes.length>d+j) assert.equal(holes[d+j],row)
        else {
          assert.equal(d+j,holes.length)
          holes.push(row)
        }
      }
    }
    assert.equal(holes.length,100)
    function step(o,p,keys) {
      const {expected,remaining,garbage_rows,locked} = predict(o,p)
      const {hold,queue} = afterHold(o,keys[0]==='Hold')
      const pos=locked+Number(!!hold)
      const [current,...next]=draws.slice(pos,pos+6)
      assert.equal(next.length,5)
      assert.deepEqual([current,...next].slice(0,queue.length),queue)
      const rows = expected.map((row,y)=>row??holes[100-remaining+garbage_rows-y-1])
      return {current,next,hold,rows,remaining,garbage_rows,locked}
    }
    let o = path[0][0]
    assert.deepEqual(o,wide[o.locked])
    for (const [before,keys,left] of path) {
      assert.deepEqual(o,before)
      let p=active(o.rows,o.current)
      for (const k of keys) p=move(o,p,k)
      o=step(o,p,keys)
      if (left !== undefined) assert.equal(o.remaining,left)
    }
    const turns=[], remaining=[o.remaining]
    // This stream belongs to the continuation policy. Reunions are measured
    // offline only. They cannot choose a move or truncate the experiment.
    let reunion=null
    function compare() {
      if (reunion===null && isDeepStrictEqual(o,wide[o.locked])) {
        reunion=o.locked-path[0][0].locked
      }
    }
    compare()
    while (o.locked<horizon && o.remaining>0) {
      let d
      if (bot) {
        bot.stdin.write(JSON.stringify(o)+'\n')
        d=JSON.parse((await responses.next()).value)
      } else d=replay[turns.length]
      o=step(o,plan(o,d),d.inputs)
      compare()
      turns.push(d)
      remaining.push(o.remaining)
    }
    console.log(JSON.stringify({turns,locked:o.locked,reunion,remaining}))
  }
} finally {
  if (bot) bot.stdin.end()
}

// Replay archived buttons directly. Does not call the deadline solver,
// the route generator or the key finder.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {spawn,move,predict,afterHold} from '../../deploy/physics.mjs'

const read=f=>readFileSync(new URL('evidence/'+f,import.meta.url),'utf8')
const table=read('panels.jsonl').trim().split('\n').map(JSON.parse)
const pos21=table[0],pos62=table.find(r=>r.panel==='reference'&&r.i===183)
const types='IOTSZJL'
const stats={trees:0,routes:0,locks:0,keys:0}
function check(p,c,h,d,original){
  const visible=new Map()
  stats.trees++
  const start=stats.locks
  for(const [i,[word,steps]]of Object.entries(c.routes).entries()){
    const u=word[0]
    assert.equal(p.mask,127)
    assert.equal(new Set(word).size,word.length)
    assert([...word].every(x=>types.includes(x)))
    assert(!/(.)\1/.test(h)&&h.length===9)
    const rows=[...h].reverse().map(x=>1023^(1<<x)).concat(p.cap)
    while(rows.length<20)rows.push(0)
    const suffix=word+[...types].filter(x=>!word.includes(x)).join('')+types
    let o={rows,hold:p.hold,current:p.q[0],next:[...p.q.slice(1),u],remaining:original?.remaining??25,
           locked:p.id[2]+1,garbage_rows:9}
    if(original)assert.deepEqual(o,original)
    let hits=0
    for(const [t,keys] of [...steps,null].entries()){
      // Stop decisions must also agree across indistinguishable worlds.
      const prefix=t+'/'+word.slice(0,t+1)
      if(!visible.has(prefix))visible.set(prefix,keys)
      assert.deepEqual(visible.get(prefix),keys)
      if(!keys)break
      assert(keys.at(-1)==='HD'&&keys.length<=40)
      let piece=spawn(o.rows,o.current)
      for(const [n,key]of keys.entries()){
        assert(key!=='Hold'||n===0)
        assert(key!=='HD'||n===keys.length-1)
        piece=move(o,piece,key)
      }
      const a=afterHold(o,keys[0]==='Hold')
      assert.equal(piece.piece,a.piece)
      const next=predict(o,piece)
      hits+=next.digs
      assert(t+1-hits<=2)
      if(t===steps.length-1)assert.equal(next.digs,1)
      // These bottom rows cannot reach the top in this task.
      const rows=next.expected
      for(let j=next.refill-1;j>=0;j--)rows[j]=rows[j+1]===1022?1021:1022
      o={rows,current:a.queue[0],hold:a.hold,next:[...a.queue.slice(1),suffix[t+1]],
         remaining:next.remaining,locked:next.locked,garbage_rows:next.garbage_rows}
      stats.keys+=keys.length
      stats.locks++
    }
    assert.equal(hits,d??Number(c.actual[i]))
    stats.routes++
  }
  assert.equal(stats.locks-start,c.locks)
}

for(const u of 'JZ'){
  const e=JSON.parse(read(u+'.json'))
  for(const c of Object.values(e.cases))check(pos21,c,e.h)
  if(e.guard6)check(pos21,e.guard6,e.h)
}
for(const c of read('witness.jsonl').trim().split('\n').map(JSON.parse))
  check(c.h===pos62.h?pos62:pos21,c,c.h,c.k)
const a=JSON.parse(read('actual.json'))
for(const c of a.cases)check(pos62,c,c.h,c.k,a.original)
console.log('Archived trees replayed',stats)

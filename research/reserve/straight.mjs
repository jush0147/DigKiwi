// Generate and replay input witnesses from the known first bag and five
// visible hole columns. No following bag is provided to this search.
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { cells, spawn, move, predict, afterHold } from '../../deploy/physics.mjs'

function witness([bag,holes,path]) {
  const known = bag.slice(0,6)
  assert.equal(bag,known+[...'IJLOSTZ'].find(x=>!known.includes(x)))
  assert(!['SZ','ZS'].includes(bag.slice(0,2)))
  let source = [...bag]
  let newest = Number(holes.at(-1))
  function refill() {
    newest = newest===0 ? 1 : 0
    return 1023^(1<<newest)
  }
  const rows=[...holes].map(c=>1023^(1<<Number(c))).reverse()
  while(rows.length<9) rows.unshift(refill())
  while(rows.length<20) rows.push(0)
  let o={rows,garbage_rows:9,current:source.shift(),hold:null,
         next:source.slice(0,5),locked:0,remaining:100}
  const plan=[]
  for (const [piece,r,col,cap] of path) {
    const keys=[]
    let p=spawn(o.rows,o.current)
    function press(k) {
      p=move(o,p,k)
      keys.push(k)
    }
    const swap=piece!==o.current
    if(swap) press('Hold')
    if(r) press(['','CW','Rot180','CCW'][r])
    const dx=col-Math.min(...cells(p).map(c=>c[1]))
    for(let n=0;n<Math.abs(dx);n++) press(dx>0?'Right':'Left')
    press('HD')
    const v=predict(o,p)
    assert.equal(p.piece,piece)
    assert.equal(v.digs,Number(piece!=='O'))
    const kept=v.expected.slice(v.garbage_rows)
    assert.deepEqual(kept,cap.concat(Array(kept.length-cap.length).fill(0)))
    const {hold,queue}=afterHold(o,swap)
    if(swap && !o.hold) source.shift()
    const current=source.shift()
    assert.equal(current,queue[0])
    const rows=v.expected.slice()
    for(let i=v.refill-1;i>=0;i--) rows[i]=refill()
    o={current,hold,rows,next:source.slice(0,5),garbage_rows:v.garbage_rows,
       locked:v.locked,remaining:v.remaining}
    plan.push(keys)
  }
  assert.equal(o.remaining,95)
  return [bag,holes,plan]
}
process.stdout.write(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(witness)))

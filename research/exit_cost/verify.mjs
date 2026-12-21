// Replay every published direct-drop witness. The movement functions come
// from the deployment code. Complete each unplayed tail with synthetic data.
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {cells,spawn,move,afterHold,predict} from '../../deploy/physics.mjs'
const pieces='IOTSZJL'
let paths=0,locks=0,keys=0
function check(o,queue,steps) {
  paths++
  for (const [t,[p,r,x,y]] of steps.entries()) {
    const piece=pieces[p],held=piece!==o.current
    assert.equal(o.current,queue[t])
    let pos=spawn(o.rows,o.current)
    function press(k){pos=move(o,pos,k);keys++}
    if(held) press('Hold')
    assert.equal(pos.piece,piece)
    if(r) press(['','CW','Rot180','CCW'][r])
    const delta=x-Math.min(...cells(pos).map(v=>v[1]))
    for(let j=0;j<Math.abs(delta);j++)press(delta>0?'Right':'Left')
    press('HD')
    assert.equal(Math.min(...cells(pos).map(v=>v[1])),x)
    assert.equal(Math.min(...cells(pos).map(v=>v[0])),o.garbage_rows+y)
    const v=predict(o,pos)
    assert.equal(v.digs,Number(y===-1))
    const after=afterHold(o,held)
    const rows=v.expected
    for(let j=v.refill-1;j>=0;j--)rows[j]=rows[j+1]===1022?1021:1022
    o={hold:after.hold,current:after.queue[0],next:[...after.queue.slice(1),queue[t+6]??'I'],
       rows,remaining:v.remaining,garbage_rows:v.garbage_rows,locked:v.locked}
    locks++
  }
}
for(const [i,o,steps] of JSON.parse(readFileSync(process.argv[2]+'/direct.json'))) {
  assert.equal(steps.filter(s=>s[3]===-1).length,1)
  assert.equal(steps.at(-1)[3],-1)
  check(o,[o.current,...o.next],steps)
}
const costs={paths,locks,keys}
paths=locks=keys=0
for(const line of readFileSync(0,'utf8').trim().split('\n')) {
  const [o,steps]=JSON.parse(line)
  const queue=steps.map(s=>pieces[s[0]])
  o.current=queue[0]
  o.next=[...queue.slice(1),'I','I','I','I','I'].slice(0,5)
  check(o,queue,steps.map(s=>s.slice(1)))
}
console.log(JSON.stringify({costs,frontier:{paths,locks,keys}},null,2))

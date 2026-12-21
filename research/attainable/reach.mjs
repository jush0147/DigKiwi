// Upper check. All horizontal shifts, rotations and single-row falls, no
// time or key limit. Rule out every missing (word, prefix) by exhausting
// its complete supported routes. A negative result cannot rely on a key cap.
import {cells,spawn,move,fall,afterHold,predict} from '../../deploy/physics.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const {o,paths}=JSON.parse(readFileSync(0,'utf8'))
const types='IOTSZJL'
function key(points) {
  return points.map(([y,x])=>10*y+x).sort((a,b)=>a-b).join(',')
}
const cache=new Map()
function landings(rows,piece) {
  const start=spawn(rows,piece)
  const id=[piece,...rows].join(' ')
  if(cache.has(id))return cache.get(id)
  const pending=[start],seen=new Set(),targets=new Map()
  for(const p of pending) {
    const state=[p.r,p.x,p.y].join(' ')
    if(seen.has(state))continue
    seen.add(state)
    const down=fall(rows,p)
    if(down)pending.push(down)
    else targets.set(key(cells(p)),p)
    for(const k of ['Left','Right','CW','CCW','Rot180']){
      try{pending.push(move({rows},p,k))}
      catch(e){assert.match(e.message,/blocked/)}
    }
  }
  cache.set(id,targets)
  return targets
}
function check(initial,path,word){
  let o=initial
  for(const [j,m] of path.entries()){
    const [p,r,x,y]=m.split(',').map(Number),piece=types[p]
    const a=afterHold(o,piece!==o.current)
    assert.equal(a.piece,piece)
    const pts=cells({...spawn(o.rows,piece),r})
    const dx=x-Math.min(...pts.map(c=>c[1]))
    const dy=y+o.garbage_rows-Math.min(...pts.map(c=>c[0]))
    const target=key(pts.map(([i,k])=>[i+dy,k+dx]))
    const landing=landings(o.rows,piece).get(target)
    if(!landing)return j
    const v=predict(o,landing),rows=v.expected
    for(let i=v.refill-1;i>=0;i--)rows[i]=rows[i+1]===1022?1021:1022
    o={rows,garbage_rows:v.garbage_rows,hold:a.hold,current:a.queue[0],
       next:[...a.queue.slice(1),word[j]||'I'],locked:v.locked,remaining:v.remaining}
  }
  return -1
}
console.log(JSON.stringify(paths.map(([word,...path])=>check(o,path,word))))

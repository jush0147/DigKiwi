// Seek short static paths for the few exits where direct drops missed the bound.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {cells,spawn,move,predict,afterHold,fall} from '../../deploy/physics.mjs'
const pieces="IOTSZJL"
const tasks=JSON.parse(readFileSync(0,'utf8'))
function* moves(o,piece,gravity=false) {
  let p=spawn(o.rows,o.current)
  let keys=[]
  if(piece!==o.current){p=move(o,p,'Hold');keys.push('Hold')}
  const queue=[[p,keys]],seen=new Set(),land=new Set()
  for(const [p,keys] of queue) {
    const id=p.y+' '+p.x+' '+p.r
    if(seen.has(id))continue
    seen.add(id)
    const l=move(o,p,'HD'),pts=cells(l),target=pts.map(([y,x])=>10*y+x).sort().join(',')
    if(!land.has(target)){
      land.add(target)
      const x=Math.min(...pts.map(v=>v[1])),y=Math.min(...pts.map(v=>v[0]))-o.garbage_rows
      const v=predict(o,l)
      const rows=v.expected
      for(let j=v.refill-1;j>=0;j--) rows[j]=rows[j+1]===1022?1021:1022
      const a=afterHold(o,keys[0]==='Hold')
      const state={hold:a.hold,current:a.queue[0],next:[...a.queue.slice(1),'I'],locked:v.locked,
        remaining:v.remaining,rows,garbage_rows:v.garbage_rows}
      yield [[piece,x,y,l.r],state,{piece,keys:[...keys,'HD'],cells:pts,digs:v.digs,
              cap:rows.slice(v.garbage_rows).filter(Boolean)}]
    }
    if(gravity && fall(o.rows,p))queue.push([fall(o.rows,p),[...keys,"gravity"]])
    for(const k of ['Left','Right','CW','CCW','Rot180','SD']){
      try{queue.push([move(o,p,k),[...keys,k]])}catch(e){assert.match(e.message,/blocked/)}
    }
  }
}
function search(o,plan) {
  if(!plan.length)return []
  const [[p,col,row,rot],...rest]=plan
  for(const [[,x,y,r],u,action] of moves(o,p)){
    if((col!=null&&x!==col)||(row!=null&&y!==row)||(rot!=null&&r!==rot))continue
    const path=search(u,rest)
    if(path)return [action,...path]
  }
}
const plans={
  30:[['S',0],['O',0],['Z',4,0],['L',8,0,3],['T',5,0,0],['S',2,-1]],
  75:[['L',5,-1]]
}
for(const [i,o,direct] of tasks) {
  if(i===63) {
    const count={}
    for(const p of [o.hold,o.current]) {
      const options=[...moves(o,p,true)]
      assert(options.every(([,u])=>u.remaining===o.remaining))
      count[p]=options.length
    }
    const steps=direct.map(([p,r,x,y])=>[pieces[p],x,y])
    const route=search(o,steps)
    assert(route && route.length===2)
    console.log(JSON.stringify({i,count,route}))
  } else {
    const route=search(o,plans[i])
    assert(route && route.at(-1).digs===1)
    console.log(JSON.stringify({i,route}))
  }
}

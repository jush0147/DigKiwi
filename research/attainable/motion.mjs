import {cells,spawn,move,afterHold,predict,plan} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'
const types='IOTSZJL'
const rot=['','CW','Rot180','CCW']
function signature(pts){
  const bottom=Math.min(...pts.map(c=>c[0])),left=Math.min(...pts.map(c=>c[1]))
  return [bottom,left,...pts.map(([y,x])=>10*(y-bottom)+x-left).sort((a,b)=>a-b)].join('_')
}
const memo=new Map()
function inputs(o,piece,r,x,y,straight) {
  const hold=piece!==o.current
  const initial=spawn(o.rows,piece)
  const key=piece+'|'+o.rows.join(',')+'|'+r+'|'+x+'|'+y
  let path
  if(straight){
    path=r?[rot[r]]:[]
    const dx=x-Math.min(...cells({...initial,r}).map(p=>p[1]))
    path.push(...Array(Math.abs(dx)).fill(dx<0?'Left':'Right'),'HD')
  }else if(memo.has(key)){
    path=memo.get(key)
  }else{
    const queue=[[initial,[]]],seen=new Set()
    const a=signature(cells({...initial,r})).split('_')
    const target=[y,x,...a.slice(2)].join('_')
    for(const [p,keys] of queue){
      const id=p.r+' '+p.x+' '+p.y
      if(seen.has(id))continue
      seen.add(id)
      if(signature(cells(move(o,p,'HD')))===target){path=[...keys,'HD'];break}
      for(const k of ['Left','Right','CW','CCW','Rot180','SD']){
        try{queue.push([move(o,p,k),[...keys,k]])}catch(e){assert.match(e.message,/blocked/)}
      }
    }
    memo.set(key,path)
  }
  return path?(hold?['Hold',...path]:path):null
}

export function replay(initial,word,route,straight) {
  let o=initial, steps=[]
  const out=word+types+types
  for(const [t,[p,r,x,y]] of route.entries()){
    const piece=types[p]
    const keys=inputs(o,piece,r,x,y+o.garbage_rows,straight)
    if(!keys)return {failed:t}
    const d={action:'play',piece,rotation:r,column:x,row:y+o.garbage_rows,inputs:keys}
    const landing=plan(o,d)
    const a=afterHold(o,keys[0]==='Hold')
    assert.equal(a.piece,piece)
    const v=predict(o,landing),rows=v.expected
    assert.equal(v.digs,Number(y===-1))
    for(let j=v.refill-1;j>=0;j--)rows[j]=rows[j+1]===1022?1021:1022
    steps.push({piece,keys,cells:cells(landing),digs:v.digs,cap:rows.slice(v.garbage_rows).filter(Boolean)})
    o={hold:a.hold,current:a.queue[0],next:[...a.queue.slice(1),out[t]],locked:v.locked,remaining:v.remaining,
         rows,garbage_rows:v.garbage_rows}
  }
  const times=steps.flatMap((s,j)=>s.digs?[j+1]:[])
  return {steps,a:+(times[5]<=8),b:+(times[6]<=10)}
}

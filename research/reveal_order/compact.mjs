// Alternate implementation of the finite movement graph. Precompute local
// offsets, then visit (orientation,x,y) once. Match occupied cells, accounting
// for symmetric rotations, rather than insisting on a particular pivot.
import rules from '../../support/guideline.json' with { type: 'json' }
import assert from 'node:assert/strict'

const info={}
for(const piece of 'IOTSZJL'){
  const spec=rules.minos[piece]
  info[piece]=[]
  let positions=spec.coords
  for(let r=0;r<4;r++){
    const left=Math.min(...positions.map(p=>p[1])),base=Math.min(...positions.map(p=>p[0]))
    const signature=positions.map(([i,j])=>10*(i-base)+j-left).sort((a,b)=>a-b).join(',')
    const rotations=[1,3,2].map(d=>{
      const next=(r+d)&3
      const kicks=piece==='O'?[[0,0]]:d===2?[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]:spec.kicks[(d===1?'>':'<')+next]
      return [next,kicks]
    })
    info[piece].push({left,base,signature,positions,rotations})
    positions=positions.map(([y,x])=>[spec.width-1-x,y])
  }
}
export function compact(rows,start,r,x,y,free){
  const piece=start.piece,s=info[piece],target=s[r].signature
  const pending=[[start.r,start.x,start.y]],visited=new Set()
  const legal=(p,u,v)=>{
    for(const [dy,dx] of s[p].positions){
      const i=v+dy,j=u+dx
      if(i<0||j<0||j>9||((rows[i]??0)>>j&1))return false
    }
    return true
  }
  for(const [p,u,v] of pending){
    assert(u>=-4&&u<16)
    const key=(v*20+u)*4+p
    if(visited.has(key))continue
    visited.add(key)
    const spec=s[p]
    let w=v
    while(legal(p,u,w-1))w--
    if(u+spec.left===x && w+spec.base===y && spec.signature===target)
      return {piece,x:u,y:w,r:p}
    if(w<v)pending.push([p,u,free?v-1:w])
    for(const col of [u-1,u+1])if(legal(p,col,v))pending.push([p,col,v])
    for(const [q,kicks] of spec.rotations)
      for(const [dy,dx] of kicks)if(legal(q,u+dx,v+dy)){
        pending.push([q,u+dx,v+dy])
        break
      }
  }
}

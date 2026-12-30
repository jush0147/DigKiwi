// Adapted from ../first_split/engine.mjs. Bias the bounding-box
// origin by four so legal floor rotations may have negative y.
import {types} from '../last_source/solver.mjs'
import rules from '../../support/guideline.json' with {type:'json'}

const poses={}
for(const p of types) {
  const m=rules.minos[p]
  let cells=m.coords
  poses[p]=[]
  for(let r=0;r<4;r++) {
    const bottom=Math.min(...cells.map(x=>x[0])),left=Math.min(...cells.map(x=>x[1]))
    const rows=[]
    for(const [y,x] of cells) rows[y-bottom]|=1<<(x-left)
    const turns=[1,3,2].map(k=>{
      const to=(k+r)%4
      const list=p==='O'?[[0,0]]:k===2?[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]:
                 m.kicks[(k===1?'>':'<')+to]
      return {to,list}
    })
    poses[p].push({bottom,left,cells,shape:rows.join('.'),turns})
    cells=cells.map(([y,x])=>[m.width-1-x,y])
  }
}
const pathQueue=new Int32Array(4096),seen=new Int32Array(4096)
let round=0

function fits(a,g,h,rot,y,x) {
  for (let j=0;j<4;j++) {
    const pt=rot.cells[j], r=y+pt[0]-g,c=x+pt[1]
    if(c<0||c>9||r< -1||(r===-1 ? c!==h : a[r] & (1<<c)))return false
  }
  return true
}
function spawn(a,g,h,p) {
  return fits(a,g,h,poses[p][0],...rules.minos[p].spawn)
}
function open(a,g,f,y) {
  if(g+a.length>16)return false
  for(let j=0;j<f.rows.length;j++)
    for(let k=Math.max(0,y+j);k<a.length;k++) if(f.rows[j]&a[k])return false
  return true
}
// Minimum taps through hard drop. The upper bound grants unit gravity.
function distance(a,g,h,f,y,upper) {
  const p=f.p,P=poses[p],end=y+g
  let next=0
  if(++round===2147483647){seen.fill(0);round=1}
  function add(r,v,u,d) {
    if(!fits(a,g,h,P[r],v,u))return false
    if(u< -4||u>11||v< -4||v>=60)throw Error('pose range')
    const id=((v+4)<<6)|((u+4)<<2)|r
    if(seen[id]!==round){
      seen[id]=round
      pathQueue[next++]=(d<<12)|id
    }
    return true
  }
  add(0,...rules.minos[p].spawn,0)
  for(let j=0;j<next;j++) {
    const state=pathQueue[j],r=state&3,u=((state>>2)&15)-4,v=((state>>6)&63)-4
    const d=(state>>12)+1,rot=P[r]
    let b=v
    while(fits(a,g,h,rot,b-1,u))b--
    if(rot.shape===f.shape && b+rot.bottom===end && u+rot.left===f.x)return d
    if(!upper&&d>=40)continue
    if(b<v)add(r,upper?v-1:b,u,d)
    add(r,v,u-1,d)
    add(r,v,u+1,d)
    for(const turn of rot.turns)for(const [dy,dx]of turn.list)
      if(add(turn.to,v+dy,u+dx,d))break
  }
  return Infinity
}

export {distance,spawn}

// Overapproximate movement across a fully specified band. Ignore obstacles
// outside it, but do NOT force kicks through space that might be occupied.
import {forms} from '../last_source/solver.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
import assert from 'node:assert/strict'

function relaxed(f,vacancy){
  const m=rules.minos[f.p], h=vacancy.length
  const C=[m.coords]
  for(let i=1;i<4;i++)C.push(C.at(-1).map(([y,x])=>[m.width-1-x,y]))
  const seen=new Set(),q=[]
  function add(r,x,y){
    const k=64*(y+4)+4*(x+3)+r
    if(y>h+3||seen.has(k))return
    assert(y>= -4)
    if(!C[r].every(([b,a])=>x+a>=0&&x+a<10&&
        (!(y+b>=0&&y+b<h)||vacancy[y+b]>>(x+a)&1)))return
    seen.add(k)
    q.push([r,x,y])
  }
  // All horizontal positions and rotations in free rows above the band.
  for(let r=0;r<4;r++)for(let x=-3;x<10;x++)add(r,x,h+2)
  for(const [r,x,y]of q){
    if(C[r].every(([b,a])=>f.rows[y+b]>>(x+a)&1))return true
    add(r,x+1,y);add(r,x-1,y);add(r,x,y-1)
    for(const k of [1,2,3]){
      const s=(r+k)%4
      const shifts=k===2?[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]:m.kicks[(k===1?'>':'<')+s]
      for(const [dy,dx]of shifts){
        add(s,x+dx,y+dy)
        // Later kicks cannot be considered after a guaranteed fitting pose.
        if(C[s].every(([b,a])=>x+dx+a>=0&&x+dx+a<10&&
          ((y+dy+b>=0&&y+dy+b<h&&vacancy[y+dy+b]>>(x+dx+a)&1)||
           C[r].some(([j,i])=>a+dx===i&&b+dy===j))))break
      }
    }
  }
  return false
}

// Above is the same relaxed transition function as in #365. Below we
// test the two different T orientations sharing the (1,2,1) projection.
const sameShape=[]
const casts=new Map()
for(const f of Object.values(forms).flat()){
  const k=f.p+'_'+Array.from({length:10},(_,i)=>f.rows.reduce((a,r)=>a+(r>>i&1),0)).join('')
  if(casts.has(k))sameShape.push([casts.get(k),f])
  casts.set(k,f)
}
assert.equal(sameShape.length,8)
let excluded=0
for(const [up,down] of sameShape){
  assert(up.p==='T'&&up.r===0&&down.r===2&&up.x===down.x)
  // Opposite rotations with offsets >=3 contain at least two full
  // copies of the lower cavity, already excluded in #365.
  for(const f of [up,down])assert(!relaxed(f,[...f.rows,...f.rows,f.rows[0]]))
  // Only the single / triple / single cavity can remain.
  for(let v=0;v<1024;v++){
    assert(!relaxed(up,[...up.rows,up.rows[0],v]))
    excluded++
  }
}
console.log(JSON.stringify({duplicateOrientations:sameShape.length,excluded,columns:sameShape.map(([f])=>f.x)}))

// Overapproximate movement across a fully specified band. Ignore obstacles
// outside it, but do NOT force kicks through space that might be occupied.
import {forms} from '../last_source/solver.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
import {replay} from '../attainable/motion.mjs'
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

const stats={two:0,three:0,extra:0,unresolved:[]}
for(const p of 'TSZJL')for(const f of forms[p]){
  const band=[...f.rows,...f.rows]
  stats.two++
  assert(!relaxed(f,[...band,...f.rows]))
  stats.three++
  if(!relaxed(f,band))continue
  if(p==='T'){
    for(let row=0;row<1024;row++){
      stats.extra++
      assert(!relaxed(f,[...band,row]))
    }
  }else stats.unresolved.push([p,f.r,f.x])
}
assert(stats.unresolved.every(([p,r])=>r===2&&'JL'.includes(p)))
const o={locked:15,remaining:96,garbage_rows:9,current:'J',hold:'T',next:[...'ISOLZ'],
         rows:[...Array.from({length:9},(_,j)=>1023^(1<<(j+1))),991,967,991,967,128,224,0,0,0,0,0]}
const examples=[0,2].map(y=>replay(o,'',[[5,2,3,y]],false).steps[0])
assert.deepEqual(examples[0].cap,examples[1].cap)
console.log(JSON.stringify({stats,o,examples},null,2))

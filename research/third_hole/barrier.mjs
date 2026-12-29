// Lower bound on the number of locks to the next dig after S.
import {readFileSync,writeFileSync} from 'node:fs'
import {place,distance,spawn} from '../first_split/engine.mjs'
import {types,forms} from '../last_source/solver.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
import assert from 'node:assert/strict'
const dir=process.argv[2]
const {paths}=JSON.parse(readFileSync(dir+'/tail71.json'))
const columns=[0,1,2,3,4,5,6,7,8,9]
function relaxed(a,g,h,p){
  const piece=rules.minos[p],rot=[]
  let cells=piece.coords
  for(let r=0;r<4;r++){
    const jumps=[]
    for(const k of [1,2,3]){
      const to=(r+k)%4
      const tests=p==='O'?[[0,0]]:k===2?[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]:piece.kicks[(k===1?'>':'<')+to]
      for(const [dy,dx]of tests){
        assert(Math.abs(dy)<=2)
        jumps.push([to,dy,dx])
      }
    }
    rot.push({cells,jumps})
    cells=cells.map(([y,x])=>[piece.width-1-x,y])
  }
  const top=g+a.length+3,q=[],seen=new Set()
  function add(r,y,x){
    const key=[r,y,x].join('.')
    if(y>top||seen.has(key))return
    for(const [i,j]of rot[r].cells){
      const z=y+i-g,b=x+j
      if(b<0||b>9||z< -1||(z===-1?b!==h:a[z]>>b&1))return
    }
    q.push([r,y,x])
    seen.add(key)
  }
  // Every approach from high above must pass one of these two
  // layers, since downward jumps have magnitude at most two.
  for(let r=0;r<4;r++)for(let y=top-1;y<=top;y++)for(let x=-4;x<=9;x++)add(r,y,x)
  for(const [r,y,x]of q){
    if(rot[r].cells.some(([i])=>y+i===g-1))return true
    add(r,y-1,x)
    add(r,y,x+1)
    add(r,y,x-1)
    for(const [to,i,j]of rot[r].jumps)add(to,y+i,x+j)
  }
  return false
}
const result=[]
for(const z of paths.filter(z=>z.moves[1]!=='3/1/8/1')){
  const {id,a,g,u}=z,bag='OTSJL'.replace(id[0],'').replace(id[1],'')
  assert(g===3&&bag.length===3&&u==='O')
  const possible={},entered={},before=[]
  for(const h of columns)if(h!==+id[3])for(const p of types){
    const feet=forms[p].filter(f=>f.rows[0]===1<<h&&place(a,g,h,f,-1))
    if(!feet.length)continue
    ;(possible[p]??=[]).push(h)
    if(relaxed(a,g,h,p))(entered[p]??=[]).push(h)
    if(feet.some(f=>distance(a,g,h,f,-1,false)<=40))before.push(p+h)
  }
  let states=0,clears=0
  function proof(b,m,h,pool,d,changed){
    states++
    for(const p of new Set(pool))for(const f of forms[p]){
      if(f.rows[0]===1<<h&&place(b,m,h,f,-1)){
        // Once a row has cleared, refuse to use the original barrier.
        // Before that, an actual dig would also enter the relaxed graph.
        assert(!changed&&!entered[p]?.includes(h))
      }
      if(d===2)continue
      for(let y=0;y<=b.length;y++){
        const c=place(b,m,h,f,y)
        if(!c)continue
        const line=c[1]!==9||c[0].reduce((n,v)=>n+v.toString(2).split('1').length-1,0)<
          4+b.reduce((n,v)=>n+v.toString(2).split('1').length-1,0)
        if(line)clears++
        proof(...c,h,pool.replace(p,''),d+1,changed||line)
      }
    }
  }
  for(const h of columns)if(h!==+id[3])proof(a,g,h,bag+u,0,false)
  result.push({id,move:z.moves[1],cap:a,bag,possible,entered,before,states,clears})
}
assert.equal(result.length,12)
console.log(result.map(z=>[z.id,z.move,z.before,z.clears,z.states]))
writeFileSync(dir+'/barrier.json',JSON.stringify(result,null,1)+'\n')

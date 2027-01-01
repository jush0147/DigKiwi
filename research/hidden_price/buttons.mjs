// Key-producing variant of ../lifeline/floor.mjs. Bias the bounding-box
// origin by four so legal floor rotations may have negative y.
import {lock,matrix} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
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
const parent=new Int32Array(4096),button=[]
function controls(a,g,h,f,y) {
  const p=f.p,P=poses[p],end=y+g
  let next=0
  if(++round===2147483647){seen.fill(0);round=1}
  function add(r,v,u,d,from=-1,key='') {
    if(!fits(a,g,h,P[r],v,u))return false
    if(u< -4||u>11||v< -4||v>=60)throw Error('pose range')
    const id=((v+4)<<6)|((u+4)<<2)|r
    if(seen[id]!==round){
      seen[id]=round;parent[id]=from;button[id]=key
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
    if(rot.shape===f.shape && b+rot.bottom===end && u+rot.left===f.x){
      const out=['HD']
      for(let k=state&4095;parent[k]>=0;k=parent[k])out.push(button[k])
      return out.reverse()
    }
    if(d>=40)continue
    if(b<v)add(r,b,u,d,state&4095,'SD')
    add(r,v,u-1,d,state&4095,'Left')
    add(r,v,u+1,d,state&4095,'Right')
    for(const turn of rot.turns)for(const [dy,dx]of turn.list)
      if(add(turn.to,v+dy,u+dx,d,state&4095,[null,'CW','Rot180','CCW'][(turn.to+4-r)%4]))break
  }
  throw Error('unreachable script')
}

import {decode} from './routes.mjs'

// Compile scripts before scoring either the original tape or any fork.
// R enters the public key at the first refill. Later holes do not enter it.
export function compile(o,res,choice){
  const program={},cache=new Map(),worlds=[]
  const G=o.garbage_rows
  for(const [i,path]of choice.wins){
    const word=res.bag[Math.floor(i/10)],R=i%10
    let {a,g,H,q,r,rem}=matrix(o),d=0
    H.push(R)
    const source=q.join('')+word
    for(const [j,s]of path.entries()){
      const [k,rot,x,y]=decode(s),c=source[j],p=types[k],h=H[d]
      assert(c===p||p===r)
      const f=forms[p].find(v=>v.r===rot&&v.x===x)
      const id=[g,h,s,...a].join()
      if(!cache.has(id))cache.set(id,controls(a,g,h,f,y))
      const steps=cache.get(id),keys=p===c?steps:['Hold',...steps]
      const label=[j,word.slice(0,j),d+g>G?R:'?'].join('/')
      assert(keys.length<=40)
      if(program[label])assert.deepEqual(program[label],keys)
      else program[label]=keys
      const next=lock(a,g,h,f,y,rem-d)
      a=next[0];g=next[1]
      d+=Number(y===-1)
      if(p!==c)r=c
    }
    assert.equal(d,G+1)
    worlds.push([i,path])
  }
  return {program,worlds}
}

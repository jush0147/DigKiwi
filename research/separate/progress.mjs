// Exact feasibility of at least one dig and no increase in ordinary mass
// over TWO locks. Does not score the resulting board.
import {forms,types} from '../last_source/solver.mjs'
import {lock} from '../exit_control/paths.mjs'
import {legal} from '../return_path/paths.mjs'
import {spawn} from '../first_split/engine.mjs'
import {halves} from './separate.mjs'
const byHole={},byMask={}
for(const [p,list]of Object.entries(forms)){
  byHole[p]=Array.from({length:10},(_,i)=>list.filter(f=>f.rows[0]===1<<i))
  const table=byMask[p]=Array.from({length:1024},()=>[])
  for(const f of list)for(let j=0;j<f.rows.length;j++)table[f.rows[j]].push([f,j])
}

function works(z,a,s){
  const h=z.H[a.d],cur=z.q[1]
  if(a.d&&a.c&&halves(z,a)){s.free++;return true}
  if(!spawn(a.a,a.g,h,cur))return false
  function attempt(f,y){
    s.try++
    if(!lock(a.a,a.g,h,f,y,z.rem-a.d))return false
    s.supported++
    return legal(z,a,{f,step:[types.indexOf(f.p),f.r,f.x,y]})
  }
  for(const p of cur===a.r?[cur]:[cur,a.r]){
    if(!spawn(a.a,a.g,h,p))continue
    if(!a.d){
      // Only a second dig can work. It must clear a touched ordinary
      // row at the same time unless the first already did.
      for(const f of byHole[p][h]){
        if(!a.c&&!f.rows.some((v,k)=>k>0&&(v^a.a[k-1])===1023))continue
        if(attempt(f,-1))return true
      }
    }else if(!a.c){
      // A deleted row fixes one shape row and its vertical offset.
      for(const [i,row]of a.a.entries())for(const [f,j]of byMask[p][row^1023]){
        const y=i-j
        if(y< -1||y===-1&&f.rows[0]!==1<<h)continue
        if(attempt(f,y))return true
      }
    }else{
      // Both requirements already met. Fallback if near the ceiling.
      for(const f of byHole[p][h])if(attempt(f,-1))return true
      for(const f of forms[p])for(let y=0;y<=a.a.length;y++)if(attempt(f,y))return true
    }
  }
  return false
}
export function filter(z,first){
  const s={free:0,try:0,supported:0}
  return {s,live:first.map(a=>works(z,a,s))}
}

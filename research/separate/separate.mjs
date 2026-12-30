import {lock} from '../exit_control/paths.mjs'
// Choose two replies, using only Next[0] as the second piece. Each is
// supported at the highest occupied level in its own five-column half.
import {forms} from '../last_source/solver.mjs'
const sides=[31,992]
const upper={}
for(const [p,list]of Object.entries(forms)){
  upper[p]=sides.map(side=>{
    const poses=list.filter(f=>f.rows.every(row=>(row&side)===row))
    poses.sort((a,b)=>a.rows.length-b.rows.length||a.r-b.r)
    return Array.from({length:1024},(_,i)=>poses.find(f=>f.rows[0]&i))
  })
}
export function halves(z,a){
  const q=z.q[1],out=[]
  // Spawn and rotations 0/1 are in rows >=18 for these pieces. No kick is needed.
  if(a.g+a.a.length>18)return null
  for(const [i,side]of sides.entries()){
    let y=a.a.length
    while(y&&!(a.a[y-1]&side))y--
    const top=y?a.a[y-1]:1023^(1<<z.H[a.d])
    const f=upper[q][i][top]
    if(!f||f.r>1||f.rows.length>3)throw Error('half')
    // Nonclearing reply can refill to nine, check the post-refill ceiling.
    if(Math.max(y+f.rows.length,a.a.length)+9>20)return null
    out.push({f,y})
  }
  return out
}

// If neither lock clears an ordinary row, any two nonclearing,
// nondigging replies in disjoint columns suffice. Only rotation 0 here.
export function pair(z,a){
  const ok=halves(z,a)
  if(ok||a.c||a.a.length+a.g>19)return ok
  const seen=[]
  for(const f of forms[z.q[1]])if(!f.r){
    let y=a.a.length
    high:while(y>0){
      for(let k=0;k<f.rows.length;k++)if(a.a[y-1+k]&f.rows[k])break high
      y--
    }
    if(!lock(a.a,a.g,z.H[a.d],f,y,z.rem-a.d))continue
    if(f.rows.some((v,k)=>(v|a.a[y+k])===1023))continue
    const cols=f.rows.reduce((u,v)=>u|v)
    const b=seen.find(b=>!(b.cols&cols))
    if(b)return [b,{f,y,cols}]
    seen.push({f,y,cols})
  }
  return null
}

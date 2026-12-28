// Impossibility certificate for a specified dig after ANY number of
// non-clearing preparations. Gravity and full freedom to add cells help
// the player in the relaxation. A positive result here proves failure.
import {forms} from '../last_source/solver.mjs'
import {compile,fits} from './reverse.mjs'
import assert from 'node:assert/strict'

const tables={},pieces=Object.values(forms).flat()
export const goals=Array.from({length:10},(_,x)=>pieces.filter(f=>f.rows[0]===1<<x))
export const fitsGoal=(a,f)=>f.rows.every((m,i)=>!i||!(a[i-1]&m))
const cover=s=>y=>s.rows[y-s.b]||0

// Could a new piece touch one of 'bits' without blocking the source,
// destination or final shape? Ignore support, order, turns and inventory.
function mayCover(a,required,y,bits){
  for(const f of pieces)for(let i=0;i<f.rows.length&&i<=y;i++){
    if(!(f.rows[i]&bits))continue
    if(f.rows.every((m,j)=>{
      const r=y-i+j
      return !(m&(a[r]|required(r)))&&(a[r]|m)!==1023
    }))return true
  }
  return false
}

// mode 0 grants every kick, 1 allows arbitrary cell blockers for earlier
// tests, 2 requires a possible tetromino for each new obstruction.
export function sealed(a,h,f,mode=2){
  assert(f.rows[0]===1<<h&&fitsGoal(a,f))
  const {poses,goals}=(tables[f.p]??=compile(f.p))
  const R=new Set(goals.get(f).map(id=>poses[id]))
  for(const t of R){
    if(t.b>=10)return false // all spawns have bottom >= 19 - 9
    if(t.rows.every((w,i)=>{
      for(let j=t.b+i+1;j<a.length;j++)if(w&a[j])return false
      return true
    }))return false
    const up=poses[t.id+64]
    if(fits(a,h,up))R.add(up)
    incoming:for(const {s,earlier} of t.pred){
      if(R.has(s)||!fits(a,h,s))continue
      if(mode&&earlier.length){
        const from=cover(s),to=cover(t)
        const required=y=>from(y)|to(y)|f.rows[y+1]
        for(const prev of earlier){
          if(!fits(a,h,prev))continue
          const canBlock=prev.rows.some((w,i)=>{
            const y=prev.b+i
            if(y<0)return false
            const bits=w&~required(y)
            return bits&&(mode===1||mayCover(a,required,y,bits))
          })
          if(!canBlock)continue incoming
        }
      }
      R.add(s)
    }
  }
  return true
}

export function classify(a,h,f){
  for(let k=0;k<=2;k++)if(sealed(a,h,f,k))return k
  return -1
}

// Evaluate a second first-move response with an extra reward for
// supporting outcomes in the incumbent's entire physical union.
import {count} from '../one_more_dig/matrix.mjs'
import assert from 'node:assert/strict'

function union({byPrefix}){
  const r=[]
  for(const v of byPrefix.values())for(const [j,mask] of v.entries())r[j]|=mask
  return r
}
function possible(arm){
  return arm.table.map(choices=>{
    const r=[]
    for(const b of choices.values())for(const [j,v] of union(b).entries())r[j]|=v
    return r
  })
}
function weighted({visible,table},prior,base,bonus){
  let total=0
  for(const [i,choices] of table.entries()){
    let best=0
    const gain=(mask,j)=>base*count[mask]+bonus*count[mask&prior[i][j]]
    if(visible){
      const any=[...choices.values()].map(union)
      for(let h=0;h<10;h++)
        best+=Math.max(0,...any.map(v=>v.reduce((s,x,j)=>s+gain(x&1<<h,j),0)))
    }else{
      for(const {byPrefix} of choices.values()){
        const opt=[]
        for(const v of byPrefix.values())for(const [j,x] of v.entries())
          opt[j]=Math.max(opt[j]||0,gain(x,j))
        best=Math.max(best,opt.reduce((s,x)=>s+x,0))
      }
    }
    total+=best
  }
  return total
}
export function compare({arms,menu,unit},before,after){
  const old=possible(arms[before]),next=possible(arms[after])
  const [a,v,,u]=menu[before],[b,w]=menu[after]
  const size=m=>m.flat().reduce((s,x)=>s+count[x],0)
  assert.equal(size(old),u)
  assert.equal(size(next),menu[after][3])
  const overlap=old.reduce((s,t,i)=>s+t.reduce((r,x,j)=>r+count[x&next[i][j]],0),0)
  const d=unit+1
  const normal=weighted(arms[after],old,d,1)
  const rescue=weighted(arms[after],old,1,d)
  assert.equal(Math.floor(normal/d),w)
  const retained=normal%d,canSave=Math.floor(rescue/d),atSave=rescue%d
  assert(retained<=canSave&&canSave<=overlap&&overlap<=u&&atSave<=w)
  return {before,after,sameShort:a===b,v,w,u,overlap,canSave,atSave,retained}
}

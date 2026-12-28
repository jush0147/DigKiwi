// Verify the edge example by searching only the bottom two original
// rows. Even this relaxation granting free supply and entry must fail.
import assert from 'node:assert/strict'
import {drawings} from '../last_source/geometry.mjs'

const variants=Object.values(drawings).flat()
function canFinish(start,H,spares){
  const memo=new Set()
  function dfs(a,d,s){
    if(!a.length||d===H.length)return true
    const key=[d,s,...a].join('/')
    if(memo.has(key))return false
    memo.add(key)
    for(const dig of s?[1,0]:[1])for(const f of variants){
      if(dig&&f[0]!==1<<H[d])continue
      heights:for(let y=-dig;y<=(dig?-1:a.length-1);y++){
        const b=a.slice()
        for(let j=dig;j<f.length&&j+y<a.length;j++){
          if(a[j+y]&f[j])continue heights
          b[j+y]|=f[j]
        }
        if(dfs(b.filter(m=>m!==1023),d+dig,s-1+dig))return true
      }
    }
    return false
  }
  return {ok:dfs(start,0,spares),states:memo.size}
}
for(const edge of [0,9]){
  const near=edge?8:1
  for(const f of variants)if(f[0]===1<<edge){
    assert(f[1]&1<<edge)
    assert((f[1]&1<<near)||(f[2]&1<<edge))
  }
  const holes=edge?[8,9,3,2,9]:[1,0,6,7,0]
  const lowest=edge?3:768
  const one=canFinish([lowest],holes,1),two=canFinish([lowest,0],holes,1)
  assert(one.ok&&!two.ok)
  console.log({edge,one,two})
}

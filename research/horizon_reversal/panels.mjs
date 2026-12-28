import assert from 'node:assert/strict'
import {letters} from '../one_more_dig/matrix.mjs'
import {position,old} from './positions.mjs'
import {solve,pop} from './solve.mjs'
import {types} from '../last_source/solver.mjs'

export const panels=['wide21','reference','partial']
export function selected(){
  return panels.flatMap(p=>old(p).filter(r=>r.curve.at(-1)[1]).map(r=>[p,r.i]))
}
const hex=x=>x.toString(16)
export function summary(v,k,model) {
  const {roots,result,stats,perU,slice}=solve(v,v.h.slice(0,k),model)
  const byU={}
  for(const [j,u] of letters(v.mask).entries()){
    const actions={}
    let top=0,join=0n
    for(const [key,cell] of Object.entries(roots)){
      const a=slice(cell.win,j),b=slice(cell.full,j)
      assert(!(a&~b))
      if(!b)continue
      assert(a)
      actions[key]=[pop(a),hex(a),hex(b)]
      top=Math.max(top,pop(a))
      join|=b
    }
    assert.equal(top,pop(slice(result.win,j)))
    assert.equal(join,slice(result.full,j))
    byU[u]={top,oracle:pop(join),actions}
  }
  return {k,perU,stats,byU}
}
export function match6(r,low){
  for(const [u,d] of Object.entries(r.table)){
    const a=low.byU[u].actions
    assert.deepEqual(Object.keys(a).sort(),Object.keys(d).filter(k=>d[k][1].some(Boolean)).sort())
    for(const [key,[n,w,f]] of Object.entries(a)){
      const [,counts,masks]=d[key]
      let b=1n,win=BigInt('0x'+w),full=BigInt('0x'+f)
      const m=Object.keys(r.table).reduce((s,t)=>s|(1<<types.indexOf(t)),0)
      const pool=(m^(1<<types.indexOf(u)))||127
      for(const y of letters(pool)){
        const j=types.indexOf(y)
        let score=0
        for(const last of letters((pool^(1<<j))||127)){
          assert.equal(Number(!!(full&b)),masks[j]>>types.indexOf(last)&1)
          score+=Number(!!(win&b))
          b<<=1n
        }
        assert.equal(counts[j],score)
      }
      assert.equal(n,counts.reduce((s,x)=>s+x,0))
    }
  }
  assert.equal(Object.values(low.byU).reduce((s,x)=>s+x.top,0),r.curve.at(-1)[1])
}
function compare(low,high){
  let same=true
  for(const [u,l]of Object.entries(low.byU)){
    const h=high.byU[u]
    if(Object.keys(l.actions).length!==Object.keys(h.actions).length)same=false
    for(const [key,[n,,f]]of Object.entries(l.actions)){
      const [score,,full]=h.actions[key]
      assert(score>=n&&!(BigInt('0x'+f)&~BigInt('0x'+full)))
      if(n!==score||f!==full)same=false
    }
  }
  return same
}
export function compute(panel,i){
  const v=position(panel,i)
  const {id,h,q,mask,cap,hold}=v
  const rows=[]
  for(let k=6;k<=9;k++){
    const low=summary(v,k,'keys')
    if(k===6)match6(old(panel)[i],low)
    const high=summary(v,k,'gravity')
    const {stats,byU}=high
    rows.push({...low,upperCosts:stats,...(compare(low,high)?{}:{upper:byU})})
    if(Object.values(byU).every(row=>!row.top))break
  }
  return {panel,i,id,h,q,mask,cap,hold,rows}
}

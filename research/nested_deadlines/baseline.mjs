import {input,options,scalar} from './context.mjs'
import {letters,count,bit} from '../one_more_dig/matrix.mjs'
import {types} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'

export function reference(panel,i,model='keys',item=input(panel,i)){
  const {z,old}=item
  const table={},stats={states:0,calls:0,bfs:0,queries:0}
  for(const x of letters(z.mask)){
    const row=table[x]={}
    for(const a of options(item,x)){
      const r=scalar(item,x,a.key,model)
      stats.queries++
      for(const key of ['states','calls','bfs'])stats[key]+=r.stats[key]
      const v=r.union.map((mask,k)=>{
        if(!mask)return 0
        assert(a.mask&bit(types[k]))
        return Math.max(...r.roots.map(t=>count[t.hit[k]]))
      })
      assert.equal(v.reduce((s,n)=>s+n,0),r.legal)
      row[a.key]=[a.mask,v,r.union]
    }
  }
  return {panel,i,id:item.id,holes:z.h,revealed:item.revealed,short:old.keys[1],table,stats}
}

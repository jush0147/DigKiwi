// No tape, clock, index or ground-truth word is available to the search.
import {search,choose} from './finish.mjs'
import {compile} from './buttons.mjs'
import assert from 'node:assert/strict'

export function eligible(o,d){
  return o.hold&&o.remaining===o.garbage_rows&&o.remaining>=3&&o.remaining<=8&&
    o.locked+o.remaining<=240&&d.action==='play'
}
export function policy(o,d){
  if(!eligible(o,d))return null
  const L=Math.min(8,o.remaining+3,240-o.locked)
  const result=search(o,d,L,120000)
  const certs=[],cache=new Map()
  for(let h=result.limitDone;h>=o.remaining;h--){
    const p=choose(result,h)
    if(!p)continue
    const prefix=new Map()
    let tall=false
    const scripts=p.plan.map((path,i)=>{
      if(!path)return null
      const w=p.bag[i]
      const {keys:steps,height}=compile(o,w,path,cache)
      assert(steps&&steps.length===path.length)
      // Sufficient clearance for any following spawn after the last dig.
      if(height>15)tall=true
      return steps.map((keys,j)=>{
        assert(keys.length<=40)
        const k=j+'_'+w.slice(0,j)
        if(prefix.has(k))assert.deepEqual(prefix.get(k),keys)
        else prefix.set(k,keys)
        return keys
      })
    })
    if(tall)continue
    // Compile the public first action, second after X, and suffix after XY.
    const first=prefix.get('0_'),afterX={},afterXY={}
    for(const [i,w]of p.bag.entries()){
      const x=w[0]
      afterX[x]=prefix.get('1_'+x)??null
      afterXY[w]=scripts[i]?.slice(2)??null
      assert((scripts[i]?.length??h+1)<=p.base[i])
    }
    certs.push({...p,firstKeys:first,afterX,afterXY})
  }
  return {t:o.locked,g:o.remaining,ref:result.ref,limit:L,proved:result.limitDone,
          complete:result.complete,...result.stats,certs}
}

// Call before any input, only until the first intervention.
// Use 'guard' for score, 'first' for the diagnostic, or a fixed score K.
// The numerical target is chosen before play. Return null to stay with Wide.
export function select(item,mode){
  if(!item)return null
  if(mode==='guard')return item.certs.find(p=>p.full)??null
  if(mode==='first')return item.certs[0]??null
  const left=mode-item.t
  if(left<item.g||left>item.limit)return null
  return item.certs.find(p=>p.h>=left)??null
}

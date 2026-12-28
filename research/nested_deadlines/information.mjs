// Diagnostics only. These relaxations never enter legal action selection.
import assert from 'node:assert/strict'
import {count} from '../one_more_dig/matrix.mjs'
import {size,sum} from './front.mjs'

export function information(r){
  const {total,w}=size((1<<Object.keys(r.table).length)-1)
  let earlyV=0,earlyW=0,full=0
  const empty=[0,Array(7).fill(0),Array(7).fill(0)]
  const [[max5,guarded]]=r.curve
  const legal=r.curve.at(-1)[1]
  for(const d of Object.values(r.table)){
    const actions=[empty,...Object.values(d)]
    // Early W at b only. a still has to be chosen knowing just U.
    earlyW+=Math.max(...actions.map(a=>sum(a[2].map(m=>count[m]))))
    for(let j=0;j<7;j++){
      // Early V at a. b remains independent of W.
      earlyV+=Math.max(...actions.map(a=>a[1][j]))
      full+=count[actions.reduce((mask,a)=>mask|a[2][j],0)]
    }
  }
  assert(guarded<=legal&&legal<=earlyV&&legal<=earlyW)
  assert(earlyV<=full&&earlyW<=full&&full<=total)
  if(r.panel==='wide21'){
    // For this observation one unavailable bit even attains the full bound.
    // U is known, V is not. Choose CCW on OZ, ZO, JZ, ZJ.
    let five=0,six=0
    for(const [x,d] of Object.entries(r.table)){
      for(const [j,y] of [...'IOTSZJL'].entries()){
        const leak=['OZ','ZO','JZ','ZJ'].includes(x+y)
        const a=d[leak?'2/3/6/-1':'2/2/6/-1']
        if(a[0]>>j&1)five+=w
        six+=a[1][j]
      }
    }
    assert.deepEqual([five,six],[max5,full])
    assert.deepEqual([guarded,legal,earlyV,earlyW,full],[150,181,183,181,183])
  }
  return [r.panel,r.i,total,max5,guarded,legal,earlyV,earlyW,full]
}

import assert from 'node:assert/strict'
import {price} from './price.mjs'
import {types} from '../last_source/solver.mjs'
import {letters} from '../one_more_dig/matrix.mjs'
import {rows} from '../conditional_covers/inputs.mjs'

let positive=0,checked=0
for(const [i,r] of rows.entries()){
  const {q,h,cap,hold,mask}=r
  const pool=letters(mask),u=pool[i%pool.length]
  const obs={current:q[0],hold,cap,holes:h,next:q.slice(1)+u,bagBeforeLast:pool.join('')}
  for(let k=0;k<4;k++){
    const {cases,best,winners}=price(obs,Array.from({length:4},(_,j)=>Number(k===j)))
    const old=r.rows[k],score=old?.byU[u]
    assert.equal(best,(score?.top||0)*(old?cases/old.perU:1))
    const hits=Object.keys(score?.actions||{}).filter(key=>best&&score.actions[key][0]===score.top)
    assert.deepEqual(winners.map(({piece,rotation,column,row})=>
      [types.indexOf(piece),rotation,column,row-9].join('/')).sort(),hits.sort())
    checked++
    if(best)positive++
  }
}
console.log('Matched scores and winning landing sets',checked,'including',positive,'positive queries')

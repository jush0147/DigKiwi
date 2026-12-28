// Compare against the literal observation before Wide chose its L.
// Imported only for this check. The outcomes remain conditional, not logged plays.
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {position,start} from './positions.mjs'
import {plan,cells} from '../../deploy/physics.mjs'
import {solve} from './solve.mjs'
import {witness} from './witness.mjs'
import {observation} from '../one_more_dig/inputs.mjs'

const board=position('reference',183)
const wide='6/1/3/1',early='6/3/5/1'
const file='research/horizon_reversal/evidence/'
const panel=readFileSync(file+'panels.jsonl','utf8').trim().split('\n').map(JSON.parse)
  .find(r=>r.panel==='reference'&&r.i===183)
const {observation:o,decision}=observation('dev',62,92)
const original=start(board,board.h,'T')
for(const key in original)assert.deepEqual(original[key],o[key])
assert.deepEqual(decision.inputs,['CW','Left','HD'])
const cases=[]
for(const [i,row] of panel.rows.entries()){
  const k=i+6
  const r=solve(board,board.h.slice(0,k),'keys',true)
  const scores=row.byU.T.actions,upper=(row.upper||row.byU).T.actions
  for(const key of [early,wide]){
    if(!scores[key]){
      assert(!upper[key])
      continue
    }
    const p=witness(board,board.h,k,'T',r,key)
    const routes=Object.values(p.routes)
    assert.equal(routes.length,scores[key][0])
    if(key===wide){
      // The BFS may shift and rotate in a different order. Authenticate
      // both inputs against precisely the same intended landing.
      const landing=inputs=>cells(plan(o,{action:'play',piece:'L',rotation:1,column:3,row:10,inputs}))
      assert.deepEqual(landing(routes[0][0]),landing(decision.inputs))
      for(const route of routes)route[0]=decision.inputs
    }
    cases.push({...p,upper:upper[key][0]})
    console.log(k,key,routes[0][0],routes.length,upper[key][0],p.locks)
  }
}
const data=JSON.stringify({original,inputs:decision.inputs,cases})+'\n'
if(process.argv[2]==='--save'&&process.argv[3])writeFileSync(process.argv[3],data,{flag:'wx'})
else assert(data===readFileSync(file+'actual.json','utf8').replaceAll('\r\n','\n'),'actual mismatch')
console.log('Checked literal board and inputs')

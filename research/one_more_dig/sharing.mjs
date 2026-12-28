import {emit} from './batch.mjs'
import {records} from './inputs.mjs'
import {solve,letters,bit} from './matrix.mjs'
import {menu} from './audit.mjs'
import {types} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'

export function sharing(data) {
  const work={states:0,calls:0,bfs:0,edges:0}
  const {id,z,w}=data
  const joint=solve(z,w)
  const rows=menu(joint)
  for(const x of letters(z.mask)){
    const a=solve(z,w,'keys',bit(x))
    const k=types.indexOf(x),want={}
    for(const [s,v] of Object.entries(rows))if(v[k])want[s]=v.map((m,j)=>j===k?m:0)
    assert.deepEqual(menu(a),want)
    for(const j in work)work[j]+=a.stats[j]
  }
  return {id,shared:joint.stats,separate:work}
}

const [panel,offset='0',stride='1']=process.argv.slice(2)
for(const [i,r] of records(panel).entries())if(i%(+stride)===+offset)
  emit([i,sharing(r)])

import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {prepare} from '../physical_sharing/reverse.mjs'
import {types} from '../last_source/solver.mjs'
import {observation,normalize} from '../exit_map/price.mjs'
import {choose} from './choose.mjs'
import {stress} from './stress.mjs'
import {select} from './select.mjs'

const [src,dest]=process.argv.slice(2)
const n=JSON.parse(readFileSync(src+'/draw.json')).seeds.length
const rows=[],times=[]
prepare()
for(let i=0;i<n;i++){
  const file=src+'/'+String(i).padStart(2,'0')+'.jsonl.gz'
  const game=gunzipSync(readFileSync(file)).toString().trim().split('\n').map(JSON.parse)
  for(const {observation:raw,decision,mask}of game.slice(0,-1)){
    const o=observation(raw)
    if(!o||!decision.inputs)continue
    assert.equal([...o.last].reduce((v,p)=>v|(1<<types.indexOf(p)),0),mask)
    rows.push({i,t:raw.locked,o,wide:normalize(raw,decision)})
  }
}
// Exclude file loading and stress diagnostics. Both competitors start
// from the same public input with fresh per-query caches.
for(const [j,z]of rows.entries()){
  const a=performance.now()
  const first=choose(z.o,(j&1)===0)
  const b=performance.now()
  const second=choose(z.o,(j&1)!==0)
  const c=performance.now()
  const [lazy,full]=(j&1)?[second,first]:[first,second]
  const [x,y]=(j&1)?[c-b,b-a]:[b-a,c-b]
  times.push([z.i,z.t,Math.round(x*1000),Math.round(y*1000)])
  const costs=full.costs??{}
  assert.equal(costs[lazy.move]??0,Math.max(0,...Object.values(costs)))
  assert.equal(lazy.move===null,full.move===null)
  for(const [move,lower]of Object.entries(lazy.lower??{}))assert(lower<=(costs[move]??0))
  for(const [move,exact]of Object.entries(lazy.closed??{}))assert.equal(exact,costs[move]??0)
  Object.assign(z,{lazy,full})
}
writeFileSync(dest+'/times.json',JSON.stringify(times)+'\n')
let multi=0
for(const z of rows){
  const costs=z.full.costs??{}
  if(Object.keys(costs).length<2)continue
  z.test=stress(z.o,costs)
  z.minimax=select(z.o,costs)
  assert.equal(z.test.first,z.full.move)
  if(++multi%32===0)console.log('multi',multi)
}
writeFileSync(dest+'/values.gz',gzipSync(rows.map(z=>JSON.stringify(z)+'\n').join('')))
console.log('queries',rows.length,'multi',multi)

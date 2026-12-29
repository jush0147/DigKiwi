import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {compile} from './cut.mjs'
import {evaluate} from './price.mjs'
import {signals} from './signals.mjs'
import {observation,normalize} from '../exit_map/price.mjs'
import {compile as oldTree} from '../reveal_frontier/compile.mjs'
import {evaluate as oldPrice} from '../third_hole/value.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {types} from '../last_source/solver.mjs'
const [src,dest]=process.argv.slice(2)
const N=JSON.parse(readFileSync(src+'/draw.json')).seeds.length
const data=[],times=[]
prepare()
function fast(o){
  const tree=compile(o)
  return evaluate(o,tree)
}
function previous(o){
  const rep=oldTree(o)
  return rep.tree?oldPrice(o,rep):{output:{},stats:{rows:0}}
}
for(let i=0;i<N;i++){
  const game=gunzipSync(readFileSync(src+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  for(const {observation:raw,decision,mask}of game.slice(0,-1)){
    const o=observation(raw)
    if(!o||!decision.inputs)continue
    assert.equal([...o.last].reduce((v,p)=>v|(1<<types.indexOf(p)),0),mask)
    const t=raw.locked,invert=data.length%2===1
    const a=performance.now()
    const left=(invert?fast:previous)(o)
    const b=performance.now()
    const right=(invert?previous:fast)(o)
    const c=performance.now()
    const [fresh,old]=invert?[left,right]:[right,left]
    assert.deepEqual(fresh.output,old.output,[i,t].join('/'))
    if(old.unit)assert.equal(fresh.unit,old.unit)
    assert.equal(fresh.stats.rows,old.stats.rows)
    const start=performance.now()
    const {v,arms,scores}=signals(o,compile(o))
    const end=performance.now()
    assert.deepEqual(v,fresh)
    const timesUs=(invert?[b-a,c-b]:[c-b,b-a]).concat(end-start).map(x=>Math.round(1000*x))
    times.push([i,t,...timesUs])
    data.push({i,t,o,wide:normalize(raw,decision),unit:v.unit,output:v.output,stats:v.stats,old:old.stats,arms,scores})
  }
  if((i+1)%16===0)console.log(i+1,data.length)
}
writeFileSync(dest+'/values.gz',gzipSync(data.map(z=>JSON.stringify(z)+'\n').join('')))
writeFileSync(dest+'/times.json',JSON.stringify(times)+'\n')

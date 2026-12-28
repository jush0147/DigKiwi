// Minimize a necessary preparation cost over all ways to delete original
// rows. An occupied cell in a surviving row remains in that row.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {goals,fitsGoal,sealed,classify} from './seal.mjs'
import {cells,plan,predict} from '../../deploy/physics.mjs'

const metrics=Array.from({length:1024},(_,v)=>{
  const runs=v.toString(2).padStart(10,'0').split('1')
  return [runs.join('').length,runs.reduce((n,w)=>n+Math.ceil(w.length/4),0)]
})
// Lower bounds on the pre-dig lock count, excluding the dig itself.
// Keep all minimizing row sets for the strongest of the three tests.
function deletions(a,h){
  let column=Infinity,fit=Infinity,entry=Infinity,sets=[]
  for(let d=0;d<(1<<a.length);d++){
    let need=0,min=0
    const b=[]
    for(let i=0;i<a.length;i++){
      if(!(d>>i&1)){b.push(a[i]);continue}
      const [n,r]=metrics[a[i]]
      need+=n
      min=Math.max(min,r)
    }
    const cost=Math.max(Math.ceil(need/4),min)
    if(cost>entry||((b[0]>>h)&1))continue
    column=Math.min(column,cost)
    const fs=goals[h].filter(f=>fitsGoal(b,f))
    if(!fs.length)continue
    fit=Math.min(fit,cost)
    if(!fs.some(f=>!sealed(b,h,f,0)))continue
    if(cost<entry)sets=[]
    entry=cost
    sets.push(d)
    if(!entry)break
  }
  return {column,fit,entry,sets}
}
const data=[]
for(let game=0;game<64;game++){
  const file='research/shape_credit/blind/'+String(game).padStart(2,'0')+'.jsonl.gz'
  const lines=gunzipSync(readFileSync(file)).toString().trim().split('\n').map(JSON.parse)
  lines.pop()
  const digs=lines.map(({observation:o,decision:d})=>{
    const p=plan(o,d)
    assert.equal(Math.min(...cells(p).map(c=>c[0])),d.row)
    return predict(o,p).digs
  })
  for(const [lock,{observation:o}] of lines.entries()){
    const g=o.garbage_rows
    if(g<3||o.remaining<9||!o.hold)continue
    const h=Math.log2(1023^o.rows[g-1]),a=o.rows.slice(g)
    while(a.length&&!a.at(-1))a.pop()
    if(a.length>11)continue
    const fs=goals[h].filter(f=>fitsGoal(a,f))
    const tags=fs.map(f=>classify(a,h,f))
    const {column,fit,entry,sets}=deletions(a,h)
    const actual=digs.indexOf(1,lock)-lock
    assert(column<=fit&&fit<=entry&&entry<=actual)
    assert.equal(fit===0,fs.length>0)
    assert.equal(entry===0,tags.some(v=>v!==0))
    data.push([game,lock,actual,column,fit,entry,tags])
    if(entry>fit||tags.includes(0))data.at(-1).push({a,h,forms:fs.map(f=>f.p+f.r),sets})
  }
}
const raw=data.map(r=>JSON.stringify(r)+'\n').join('')
if(process.argv[2]==='--save')writeFileSync(process.argv[3],raw,{flag:'wx'})
else assert(raw===readFileSync(new URL('evidence/deletion.jsonl',import.meta.url),'utf8').replaceAll('\r\n','\n'))
const tally=v=>Object.fromEntries([...new Set(v)].map(k=>[k,v.filter(j=>j===k).length]))
console.log(data.length,'forms',tally(data.flatMap(r=>r[6])))
console.log('increments',tally(data.map(r=>r[4]-r[3])),tally(data.map(r=>r[5]-r[4])))
console.log('bounds',...[3,4,5].map(k=>tally(data.map(r=>r[k]))))
console.log('sealed',data.filter(r=>r[4]===0&&r[5]>0).length)

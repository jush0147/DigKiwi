// Reconstruct the restored nine rows from the source positions, then
// play the common four moves and each conditional policy in deploy physics.
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {gunzipSync,gzipSync} from 'node:zlib'
import {position,start} from '../horizon_reversal/positions.mjs'
import {replay} from '../attainable/motion.mjs'
import {types} from '../last_source/solver.mjs'
import {plan,afterHold,predict} from '../../deploy/physics.mjs'

const file=name=>new URL('evidence/'+name,import.meta.url)
const panels=readFileSync('research/horizon_reversal/evidence/panels.jsonl','utf8').trim().split('\n').map(JSON.parse)
const orders=process.argv.includes('--orders')
const data=gunzipSync(readFileSync(file(orders?'orders.jsonl.gz':'policies.jsonl.gz'))).toString().trim().split('\n').map(JSON.parse)
const results=[]
let moves=0,branches=0
for(const {ref,prefix,obs,witnesses} of data){
  const r=panels[ref[0]],v=position(r.panel,r.i)
  for(const k of ['q','cap','hold','mask','h'])assert.deepEqual(v[k],r[k])
  const records=[]
  for(const {mode,first,plans} of witnesses){
    const decisions=new Map(),entries=[]
    for(const [x,y,z,route,result] of plans){
      branches++
      const holes=[...v.h].map(Number).concat(z)
      assert.notEqual(z,holes[8])
      while(holes.length<20)holes.push(holes.at(-1)===0?1:0)
      let pool=[...types].filter((p,j)=>v.mask>>j&1)
      const word=[...obs.ready.slice(1),x,y]
      for(let i=0;i<14;i++){
        if(i===5)assert.equal(pool.join(''),obs.last)
        if(i===word.length)word.push(pool[0])
        const j=pool.indexOf(word[i])
        assert(j>=0)
        pool.splice(j,1)
        if(!pool.length)pool=[...types]
      }
      let o=start(v,v.h,word[0]),d=0
      const lines=[...prefix,...route],buttons=[]
      for(const [i,label] of lines.entries()){
        moves++
        const {current,hold,next,rows,garbage_rows:g}=o
        assert.equal(next.length,5)
        if(i===4){
          assert.equal(current+next.join(''),obs.ready)
          assert.equal(hold,obs.held)
          assert.equal(g,obs.g)
          assert.deepEqual(rows.slice(g).filter(Boolean),obs.a)
          assert.equal(v.h.slice(d),obs.h)
          assert.equal(d+g>=10,ref[3]!==null)
          assert.equal(label,first)
        }
        for(let j=0;j<g;j++)assert.equal(rows[g-1-j],1023^(1<<holes[d+j]))
        if(i===5)assert.equal(next.at(-1),x)
        if(i===6)assert.equal(next.at(-1),y)
        const step=label.split('/').map(Number)
        const [p,rotation,column,b]=step
        const {steps:[s]}=replay(o,'',[step],false)
        const inputs=s.keys
        assert(inputs.length<=40)
        // Use only the prefix, elapsed locks and legally revealed data.
        // No later garbage or extra preview padding is needed to choose.
        const sees=mode==='normal'?d+g>=10:mode==='seven'?d>=7:d>=9
        if(sees)assert(d+g>=10)
        const id=[i,i>=5?x:'',i>=6?y:'',sees?z:''].join('/')
        if(decisions.has(id))assert.deepEqual(decisions.get(id),[label,inputs])
        else decisions.set(id,[label,inputs])
        buttons.push(inputs)
        const destination=plan(o,{action:'play',piece:types[p],rotation,column,row:b+g,inputs})
        const a=afterHold(o,inputs[0]==='Hold')
        const q=predict(o,destination)
        assert.equal(q.digs,Number(b===-1))
        for(let j=0;j<q.refill;j++)q.expected[q.refill-1-j]=1023^(1<<holes[d+g+j])
        d+=q.digs
        o={current:a.queue[0],next:[...a.queue.slice(1),word[i+1]],hold:a.hold,rows:q.expected,
           locked:q.locked,remaining:q.remaining,garbage_rows:q.garbage_rows}
        if(d===9)assert(i<11)
      }
      if(result)assert.equal(d,result)
      else assert.equal(route.length,1)
      assert(lines.length<=12)
      entries.push([x,y,z,result,buttons])
    }
    records.push({mode,first,entries})
  }
  results.push({ref,records})
}
const body=results.map(x=>JSON.stringify(x)+'\n').join('')
const path=file(orders?'order-buttons.jsonl.gz':'buttons.jsonl.gz')
if(process.argv.includes('--save'))writeFileSync(path,gzipSync(body),{flag:'wx'})
else assert(gunzipSync(readFileSync(path)).toString()===body)
console.log({moves,branches})

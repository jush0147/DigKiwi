// node audit.mjs ARCHIVE check. The imported module reads the archive path.
import {read,run,stream,seeds,report} from '../option_value/replay.mjs'
import {afterHold,predict,move,spawn,plan} from '../../deploy/physics.mjs'
import {analyze} from './policy.mjs'
import {returns,begin} from './paths.mjs'
import {query} from './query.mjs'
import assert from 'node:assert/strict'

function lock(o,k,x){
  const a=afterHold(o,k[0]==='Hold')
  const p=predict(o,k.reduce((p,v)=>move(o,p,v),spawn(o.rows,o.current)))
  assert(k.length<=40&&k.at(-1)==='HD'&&!k.slice(1).includes('Hold')&&!k.slice(0,-1).includes('HD'))
  return {current:o.next[0],next:[...o.next.slice(1),x],hold:a.hold,remaining:p.remaining,locked:p.locked,
          garbage_rows:p.garbage_rows,rows:p.expected}
}
function ident(o){return JSON.stringify([o.remaining,o.garbage_rows,o.hold,...o.rows])}
function ordinary(o){
  return o.rows.slice(o.garbage_rows).reduce((s,x)=>s+x.toString(2).split('1').length-1,0)
}
const records=[]
const host=process.argv[3]
let replies=0,proofs=0
for(const [i,seed] of seeds.entries()){
  const name=String(i).padStart(2,'0')
  const rows=read(name+'.jsonl.gz').split('\n').map(v=>JSON.parse(v))
  const end=rows.pop()
  assert.equal(end.seed,seed)
  assert.equal(end.source,'reject')
  assert.equal(end.strategy,'wide')
  assert.equal(end.limit,240)
  assert.equal(end.bound,null)
  const [events,back]=JSON.parse(read(name+'.json.gz'))
  const game={trace:rows.map(r=>[r.observation,r.decision.inputs]),pieces:end.pieces,
              status:end.status,remaining:100-end.cleared}
  const tape=stream()
  assert.equal(back.pieces,game.pieces)
  assert.equal(back.remaining,game.remaining)
  assert.equal(back.topout,end.status==='topout')
  assert.equal(back.trace.length,game.trace.length)
  assert.equal(events.length,game.trace.length)
  run('wide',game,tape)
  run('actual',{...back,status:end.status},tape)
  let skip=false
  for(const [t,f] of events.entries()){
    const o=rows[t].observation,w=rows[t].decision
    const taken=!!(!skip&&f&&f.take>=0)
    if(!skip){
      assert.deepEqual(back.trace[t],[o,taken?f.offers[f.take].keys:w.inputs])
    }
    skip=taken
    const batches=f?[f.second,...f.offers.map(x=>x.reply)]:[]
    const exchange=b=>{
      const result=batches.shift()
      assert.equal(result.length,b.length)
      if(host!=='check')assert.deepEqual(query(host,b),result)
      return result
    }
    assert.deepEqual(analyze(o,w,exchange,[]),f)
    assert(!batches.length)
    if(!f)continue
    assert.equal(f.t,t)
    const x=rows[t+1].observation.next[4],j=f.pool.indexOf(x)
    assert(j>=0)
    const m=begin(o,w)
    assert.deepEqual(m.obs[j],rows[t+1].observation)
    assert.deepEqual(f.second[j],rows[t+1].decision)
    const retrospective=returns(m,[f.second[j]]).choices.length
    const endpoints=f.second.map((b,k)=>{
      replies++
      plan(m.obs[k],b)
      return lock(m.obs[k],b.inputs,'?')
    })
    const clean=endpoints.filter(e=>ordinary(e)+o.remaining-e.remaining===ordinary(o)+8)
    const width=new Set(endpoints.map(ident)).size
    const cleanWidth=new Set(clean.map(ident)).size
    if(f.offers.length){
      assert(retrospective>=f.offers.length)
      assert(cleanWidth<=1)
    }
    const tags=f.offers.map((a,l)=>{
      for(const [k,p]of [...f.pool].entries()){
        const mid=lock(o,a.keys,p)
        const v=lock(mid,a.lookup[k],'?')
        assert.deepEqual(v,endpoints[k])
        plan(mid,a.reply[k])
        assert.equal(a.leaves[k],Number(ident(v)!==ident(lock(mid,a.reply[k].inputs,'?'))))
        assert.equal(a.delta[k],w.inputs.length+f.second[k].inputs.length-a.keys.length-a.lookup[k].length)
        if(taken&&l===f.take&&k===j)assert.deepEqual(back.trace[t+1],[mid,a.lookup[k]])
        proofs++
      }
      const base=f.base.join(''),alt=a.profile.join('')
      let gain=0,loss=0
      for(let n=0;n<base.length;n++){
        if(base[n]==='Y'&&alt[n]==='N')loss++
        if(base[n]==='N'&&alt[n]==='Y')gain++
      }
      return {leave:a.leaves[j],possible:Number(a.leaves.includes(1)),uniform:a.leaves.reduce((s,x)=>s+x,0)/a.leaves.length,
              gain,loss,unknown:Number((base+alt).includes('?')),different:Number(a.step[0]!=='IOTSZJL'.indexOf(w.piece))}
    })
    const any=fn=>Number(tags.some(fn))
    records.push({i,t,n:f.pool.length,x,one:f.one,retrospective,width,cleanWidth,offers:tags.length,
      possible:any(v=>v.possible),actual:any(v=>v.leave),uniform:tags.length?Math.max(...tags.map(v=>v.uniform)):0,
      gain:any(v=>v.gain),loss:any(v=>v.loss),strict:any(v=>v.gain&&!v.loss&&!v.unknown),
      unknown:any(v=>v.unknown),different:any(v=>v.different),taken:Number(taken),saved:taken?f.offers[f.take].delta[j]:0})
  }
}
console.log(JSON.stringify({records,report:{games:seeds.length,replies,proofs,wide:report.wide,back:report.actual,keys:report.keys}}))

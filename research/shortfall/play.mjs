// Conditional experiment. Only the normal public Observation is sent to Wide.
// Equal observations in the same lock use a common deterministic reply.
import {readFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {plan,predict,spawn,move,afterHold} from '../../deploy/physics.mjs'

const obj=o=>JSON.stringify(o)
function advance(o,inputs,landing,q,h,t,rem){
  assert(inputs.length<=40&&inputs.at(-1)==='HD'&&!inputs.slice(0,-1).includes('HD')&&!inputs.slice(1).includes('Hold'))
  const p=landing??inputs.reduce((p,k)=>move(o,p,k),spawn(o.rows,o.current))
  const a=afterHold(o,inputs[0]==='Hold')
  assert.equal(p.piece,a.piece)
  const b=predict(o,p),d=rem-b.remaining,rows=b.expected
  for(let j=0;j<b.garbage_rows;j++){
    const v=1023^(1<<h[d+j]),r=b.garbage_rows-1-j
    if(rows[r]===null)rows[r]=v
    assert.equal(rows[r],v)
  }
  return {locked:b.locked,current:q[t+1],next:[...q.slice(t+2,t+7)],hold:a.hold,remaining:b.remaining,
             garbage_rows:b.garbage_rows,rows}
}
export function play(root,tests,host){
  const {arms,o}=root
  const scripts=arms.map((a,i)=>['P'+i,a.keys])
  const seen=new Set()
  for(const [i,a]of arms.entries())if(!seen.has(a.first)){
    seen.add(a.first);scripts.push(['F'+i,a.keys.slice(0,1)])
  }
  scripts.push(['W',[]])
  const cases=tests.flatMap(({q,h},i)=>scripts.map(([arm,script])=>({i,arm,script,q,h,s:o,trace:[]})))
  for(let t=0;t<210-o.locked;t++){
    const alive=cases.filter(c=>c.s.remaining&&!c.error)
    if(!alive.length)break
    const table=new Map()
    for(const c of alive)if(t>=c.script.length)table.set(obj(c.s),null)
    if(table.size){
      const orders=execFileSync(host,{input:[...table.keys()].join('\n')+'\n',encoding:'utf8',maxBuffer:1<<25}).trim().split('\n').map(JSON.parse)
      assert.equal(orders.length,table.size)
      let j=0
      for(const k of table.keys())table.set(k,orders[j++])
    }
    for(const c of alive){
      assert.equal(c.q.slice(t,t+6),c.s.current+c.s.next.join(''))
      const w=t<c.script.length?null:table.get(obj(c.s))
      if(w&&w.action!=='play'){c.error=w;continue}
      const keys=w?w.inputs:c.script[t]
      const landing=w?plan(c.s,w):null
      c.trace.push(keys)
      c.s=advance(c.s,keys,landing,c.q,c.h,t,o.remaining)
    }
  }
  return cases.map(c=>({i:c.i,arm:c.arm,trace:c.trace,final:c.s,status:!c.s.remaining?'finish':c.error?'failure':'limit',error:c.error}))
}
if(import.meta.filename===process.argv[1]){
  const {root,tests}=JSON.parse(readFileSync(0))
  console.log(JSON.stringify(play(root,tests,process.argv[2])))
}

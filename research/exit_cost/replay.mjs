import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {spawn,move,cells,predict,afterHold} from '../../deploy/physics.mjs'

const dir=process.argv[2]
const {initial,inputs}=JSON.parse(readFileSync(dir+'/case.json'))
const bag='IOTZJL'
const traces=[]
for (const a of bag) for (const b of bag) if(a!==b) {
  for(const kind of ['right','delay',...('IJL'.includes(a)?[a]:[]),...(a+b==='ZI'?['actual']:[])]) {
    const tail=a+b+[...bag].filter(p=>p!==a&&p!==b).join('')+'OTSZIJL'
    let o=initial
    const states=[]
    for(const [t,keys] of inputs[kind].entries()){
      assert.equal(o.next.length,5)
      assert.equal(keys.at(-1),'HD')
      let p=spawn(o.rows,o.current)
      for(const k of keys) p=move(o,p,k)
      const {hold,queue,piece}=afterHold(o,keys[0]==='Hold')
      assert.equal(piece,p.piece)
      const v=predict(o,p)
      const rows=v.expected
      for(let j=v.refill-1;j>=0;j--) rows[j]=rows[j+1]===1022?1021:1022
      states.push({piece,keys,cells:cells(p),digs:v.digs,cap:rows.slice(v.garbage_rows).filter(Boolean)})
      o={hold,current:queue[0],next:[...queue.slice(1),tail[t]],locked:v.locked,remaining:v.remaining,
        rows,garbage_rows:v.garbage_rows}
    }
    const times=states.flatMap((s,i)=>s.digs?[i+5]:[])
    const goal={right:9,delay:11,actual:13}[kind]??12
    assert.deepEqual(times,[6,7,kind==='delay'?9:8,goal],kind+' '+a+b)
    if(!['right','delay'].includes(kind))assert.deepEqual(states[3].cap,[1007,1003,384])
    traces.push({kind,pair:a+b,states})
  }
}
assert.equal(traces.length,76)
writeFileSync(dir+'/routes.json',JSON.stringify(traces)+'\n')
console.log(traces.length,'routes')

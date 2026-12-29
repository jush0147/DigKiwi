import {readFileSync} from 'node:fs'
import {query} from './query.mjs'
import {move,spawn,predict,plan,afterHold} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'
const {o,first,answers,tests}=JSON.parse(readFileSync(0))
const cases=tests.flatMap(({q,h})=>first.map((k,j)=>({q,h,k,j,state:o,trace:[]})))
for(let t=0;t<12;t++){
  const orders=t?query(process.argv[2],cases.map(c=>c.state)):null
  for(const [i,c]of cases.entries()){
    const a=c.state
    assert.equal(c.q.slice(t,t+6),a.current+a.next.join(''))
    if(t===1)assert.deepEqual(orders[i],answers[c.j])
    const inputs=orders?orders[i].inputs:c.k
    c.trace.push([a,inputs])
    const landing=orders?plan(a,orders[i]):inputs.reduce((p,k)=>move(a,p,k),spawn(a.rows,a.current))
    const z=predict(a,landing)
    const rows=z.expected,d=o.remaining-z.remaining
    for(let j=0;j<z.garbage_rows;j++){
      const r=z.garbage_rows-j-1,v=1023^(1<<c.h[d+j])
      if(rows[r]===null)rows[r]=v
      assert.equal(rows[r],v)
    }
    const {hold}=afterHold(a,inputs[0]==='Hold')
    c.state={current:c.q[t+1],next:[...c.q.slice(t+2,t+7)],rows,hold,remaining:z.remaining,
             locked:z.locked,garbage_rows:z.garbage_rows}
  }
}
console.log(JSON.stringify(cases.map(c=>({trace:c.trace,pieces:o.locked+12,remaining:c.state.remaining,
                                            final:c.state,status:c.state.remaining?'limit':'finish'}))))

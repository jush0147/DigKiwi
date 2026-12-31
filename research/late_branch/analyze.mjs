// The driver can read the historical tape. The controller 'correct' has only
// the public state, the proposed move, and the outstanding dig count.
import {readFileSync} from 'node:fs'
import {price} from './price.mjs'
import {correct,known} from './correct.mjs'
import {supply,decode} from './late.mjs'
import {normalize} from '../exit_control/paths.mjs'
import assert from 'node:assert/strict'
import {performance} from 'node:perf_hooks'
const rows=readFileSync(0,'utf8').trim().split('\n').map(JSON.parse)
const end=rows.pop()
const windows=[],timing=[]
let first=null
const step=(o,d)=>normalize(o,d).split('/').map(Number)
const key=v=>v.join('/')
const same=(a,b)=>key(a)===key(b)
const remain=t=>t<rows.length?rows[t].observation.remaining:100-end.cleared
for(const [t,row]of rows.entries()){
  const {observation:o,decision:d}=row
  if(!o.hold||o.garbage_rows<7||t>231||d.action!=='play')continue
  const s=performance.now()
  const {summary,p,free,fast,wait,safe}=price(o,d)
  const ms=performance.now()-s
  const k=7-o.remaining+remain(t+3)
  let x=null,elapsed=null
  if(rows[t+3]?.decision?.action==='play'){
    const {observation:b,decision:c}=rows[t+3]
    const z=performance.now()
    x=correct(b,c,k)
    elapsed=performance.now()-z
    if(!first&&x.status===3)first={t:t+3,k,route:x.route,keys:x.keys}
  }
  timing.push([t,ms,elapsed])
  // Only after the decisions, measure retrospective support on this tape.
  const report={summary,status:x?.status??-1,hit:o.remaining-remain(t+9)>=7}
  if(x?.status===3)assert(!report.hit)
  if(rows[t+3]&&rows.slice(t,t+3).every(v=>v.decision.action==='play')){
    const w=rows.slice(t+1,t+4).map(v=>v.observation.next[4]).join('')
    const {bits}=supply(p.pool),j=p.bag.indexOf(w)
    assert(j>=0)
    const bit=bits[j]
    report.test=w
    report.wins=[free.late,free.now,fast.now,wait,safe].map(v=>Number(Boolean(v.mask&bit)))
    const stem=rows.slice(t,t+3).map(v=>step(v.observation,v.decision))
    let last=-1
    for(const g of p.groups)if(g.arrivals.some(a=>a&&(a.mask&bit))){
      let i=0
      while(i<3&&same(decode(g.steps[i]),stem[i]))i++
      last=Math.max(last,i)
    }
    // Independent suffix queries must agree about recovery after lock 3.
    if(x)assert((last===3)===(x.status!==0))
    if(report.hit)assert(last===3)
    if(last===3&&!report.hit){
      for(let j=4;j<=8&&rows[t+j];j++){
        const D=7-o.remaining+remain(t+j)
        if(!known(rows[t+j].observation,D,9-j))break
        last=j
      }
    }
    report.last=report.hit?9:last
  }
  windows.push(report)
}
console.log(JSON.stringify({windows,first,timing}))

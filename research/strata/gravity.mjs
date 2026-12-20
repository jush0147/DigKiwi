// Scenario checks only. Predict each input from its actually shifted pose.
import { createInterface } from 'node:readline'
import { spawn, move, fall, plan } from '../../deploy/physics.mjs'

function check(o,d,ready,interval,period,phase,spacing) {
  let p=spawn(o.rows,o.current), tick=phase*period
  let contact=fall(o.rows,p) ? Infinity : 0
  const first=interval-(d.inputs.length-1)*spacing
  if (first+1e-6<ready) throw Error('input before decision')
  for (const [j,k] of d.inputs.entries()) {
    const at=first+j*spacing
    while (tick<=at) {
      p=fall(o.rows,p)??p
      if (!fall(o.rows,p)) contact=Math.min(contact,tick)
      tick+=period
    }
    if (at-contact>=350) return 'contact'
    try {
      plan(o,d,p,j)
      p=move(o,p,k)
    } catch {
      return 'route'
    }
    if (!fall(o.rows,p)) contact=Math.min(contact,at)
  }
  return 'ok'
}

for await (const line of createInterface({input:process.stdin})) {
  const {moves,scenarios}=JSON.parse(line)
  const out=scenarios.map(([period,phase,spacing,delay])=>{
    let first=-1,route=0,contact=0
    const duration=[]
    for (const [i,[o,d,ms]] of moves.entries()) {
      const ready=ms+delay
      const interval=Math.max(1000/3.7+Math.max(0,ready-100),ready+3+(d.inputs.length-1)*spacing)
      duration.push(interval)
      const why=check(o,d,ready,interval,period,phase,spacing)
      if (why==='ok') continue
      if (first===-1) first=i
      if (why==='route') route++
      else contact++
    }
    return {first,route,contact,duration}
  })
  console.log(JSON.stringify(out))
}

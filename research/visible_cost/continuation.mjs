// Decode the archived inputs back into placement coordinates. No planning.
import {readFileSync} from 'node:fs'
import {spawn,move,cells} from '../../deploy/physics.mjs'
const trace=JSON.parse(readFileSync(0))
const out=trace.map(([o,inputs])=>{
  let p=spawn(o.rows,o.current)
  for(const k of inputs)p=move(o,p,k)
  const a=cells(p)
  return {action:'play',piece:p.piece,rotation:p.r,row:Math.min(...a.map(([y])=>y)),
          column:Math.min(...a.map(([,x])=>x)),inputs}
})
console.log(JSON.stringify(out))

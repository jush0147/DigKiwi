import {readFileSync} from 'node:fs'
import {position} from '../horizon_reversal/positions.mjs'
import {graph} from './graph.mjs'

export const rows=readFileSync('research/horizon_reversal/evidence/panels.jsonl','utf8')
  .trim().split('\n').map(JSON.parse)
export const tag=r=>r.panel+'-'+r.i
export function make(i,model='keys'){
  const {panel,i:j}=rows[i]
  const pos=position(panel,j),start=performance.now(),cpu=process.threadCpuUsage()
  const data=graph(pos,model)
  const {user,system}=process.threadCpuUsage(cpu)
  return {data,time:[Math.round(performance.now()-start),user+system]}
}

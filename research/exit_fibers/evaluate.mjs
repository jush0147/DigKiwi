// Public observations only. No seeds or paired outcomes.
import {enumerate}from './worlds.mjs'
import {score,tree}from './menu.mjs'
import {weight}from '../hidden_price/routes.mjs'
import {readFileSync}from 'node:fs'
import {performance}from 'node:perf_hooks'
export const selected=227
export function evaluate(o){
  const t0=performance.now()
  const {items,bag,last,visits,paths}=enumerate(o)
  const geo=performance.now()-t0
  const t1=performance.now()
  const {values,head,edges,hist,static:fixed}=score(tree(items))
  const dp=performance.now()-t1
  return {t:o.locked,g:o.garbage_rows,unit:bag.length*(18-weight(last))*272,
    visits,paths,items,...values,head,edges,hist,fit:fixed[selected],half:fixed[31],
    fixed:items.length?[...fixed]:[],geo,dp}
}
if(process.argv[1]===import.meta.filename){
  const obs=JSON.parse(readFileSync(0,'utf8'))
  console.log(JSON.stringify(obs.map(evaluate)))
}

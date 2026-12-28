// Reprice a stored position. The selected move is a representative
// first landing, not a set of buttons for a new game.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {evaluator,terminals} from './query.mjs'
import {rows} from './inputs.mjs'
import {layout} from './graph.mjs'

const [panel,i,u,...strings]=process.argv.slice(2)
const weights=strings.map(Number)
const index=rows.findIndex(r=>r.panel===panel&&r.i===Number(i))
assert(index>=0&&weights.length===4&&weights.some(Boolean)&&weights.every(x=>Number.isInteger(x)&&x>=0&&x<=1e6),
       'node research/conditional_covers/price.mjs PANEL INDEX U w6 w7 w8 w9 (nonnegative integer weights, up to 1000000)')
const row=rows[index],j=Object.keys(row.rows[0].byU).indexOf(u)
assert(j>=0,'impossible U')
const file=new URL('evidence/graphs.jsonl.gz',import.meta.url)
const g=JSON.parse(gunzipSync(readFileSync(file)).toString().split('\n')[index])
const tree=g.small.map(layer=>layer.map(out=>({actions:out.map(to=>({to}))})))
tree.push(g.reps.map(t=>({values:g.term[t].map(x=>BigInt('0x'+x))})))
const data={tree,...layout(row.mask)}
const fn=evaluator(tree,data,terminals(data))
const pay=new Float64Array(data.width[0]*5)
for(let l=0;l<pay.length;l+=5)for(let k=1;k<=4;k++)pay[l+k]=pay[l+k-1]+weights[k-1]
const best=fn.run(pay)[j]
const options=g.retained[0][0].map((key,n)=>({key,total:fn.actions[n][j]}))
console.log({panel,index:row.i,U:u,weights,wordCount:data.width[1],best,mean:best/data.width[1],
  representatives:options.filter(a=>a.total===best).map(a=>a.key)})

import {records,observation} from './research/one_more_dig/inputs.mjs'
import {starters} from './research/one_more_dig/opening.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
const T='IOTSZJL',ORDER=process.argv[2],out=process.argv[3]
const idx=c=>ORDER.indexOf(c)
const cap=c=>c.reduce((s,r,i)=>s+(BigInt(r)<<BigInt(10*i)),0n).toString()
const put=(o,c)=>{const v={...o,rows:o.rows.slice()};v.rows[o.garbage_rows-5]=1023^(1<<c);return v}
const lines=[]
// The 43 first locks of board 29, for the nine fifth holes.
const o29=observation('blind',29,99).observation,S=starters()
const seen=new Set(),A=S.map(a=>[cap(a.cap),idx(a.held),a.dig].join())
for(const c of [0,1,3,4,5,6,7,8,9])lines.push(['b29',c,A.join(';'),JSON.stringify(put(o29,c))].join('\t'))
// The tied locks of #277's sweep.
const R=records('reference'),t=readFileSync('research/one_more_dig/evidence/tied.jsonl','utf8').trim().split('\n').map(JSON.parse)
const G={};for(const x of t)(G[x.id.slice(0,3).join('/')]??=[]).push(x)
const meta={b29:S.map(a=>a.step.join('/'))}
for(const [k,v] of Object.entries(G)){
  const o=observation(...v[0].id).observation
  const L=v.map(x=>{const r=R[x.index];return [cap(r.w.cap),idx(r.z.held),r.z.dig].join()})
  meta[k]=v.map(x=>x.scores)
  for(let c=0;c<10;c++)if(v[0].scores[c]!==null)lines.push([k,c,L.join(';'),JSON.stringify(put(o,c))].join('\t'))
}
writeFileSync(out+'.tsv',lines.join('\n')+'\n');writeFileSync(out+'.json',JSON.stringify(meta))
console.log(lines.length)

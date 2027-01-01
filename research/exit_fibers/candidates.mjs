import {samples}from './source.mjs'
import {matrix,lock}from '../exit_control/paths.mjs'
import {forms,types}from '../last_source/solver.mjs'
import {words}from '../hidden_price/routes.mjs'
import {gunzipSync}from 'node:zlib'
import {readFileSync}from 'node:fs'
const enc=a=>a.reduceRight((v,x)=>v*1024n+BigInt(x),0n).toString()
const ds=Object.values(forms).flat().filter(f=>!(f.rows[0]&(f.rows[0]-1)))
console.log(ds.length)
for(const f of ds)console.log(types.indexOf(f.p),Math.log2(f.rows[0]),enc(f.rows.slice(1)))
for(const folder of process.argv.slice(2)){
 const root='../'+folder+'/blind'
 const N=JSON.parse(readFileSync(root+'/draw.json')).seeds.length
 for(let i=0;i<N;i++){
  const tr=gunzipSync(readFileSync(root+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  for(const o of samples(i,root)){
    const {a,g,q,r,pool,H,rem}=matrix(o)
    if(o.locked<2||g!==4||a.length>3||rem<17)continue
    const prior=tr[o.locked-1].observation
    if(prior.remaining===rem)continue
    const prevHole=Math.log2(1023^prior.rows[prior.garbage_rows-1])
    for(const p of new Set([q[0],r]))for(const f of forms[p]){
      let y=a.length
      while(y>0&&!f.rows.some((x,j)=>x&a[y-1+j]))y--
      const b=lock(a,g,H[0],f,y,rem)
      if(!b||b[1]!==9||b[0].length>5)continue
      const left=p===q[0]?r:q[0]
      for(const w of pool){
        const src=q.slice(1).join('')+w
        const id=[folder,i,o.locked,p,f.r,f.x,y,w].join('/')
        console.log(id,g+1,enc(b[0]),types.indexOf(left),prevHole,...[...src].map(c=>types.indexOf(c)))
      }
    }
  }
 }
}

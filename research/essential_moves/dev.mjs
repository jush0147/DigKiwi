import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {compile} from '../reveal_frontier/compile.mjs'
import {project,solve} from './essential.mjs'
import {reduce} from '../reveal_frontier/loss.mjs'
const dir=process.argv[2]
const data=gunzipSync(readFileSync(dir+'/queries.gz')).toString().trim().split('\n').map(JSON.parse)
const rows=[]
for(const z of data){
 if(Object.keys(z.menu).length<2)continue
 const rep=compile(z.o)
 for(const m of ['S','both']){
  if(m==='S'&&Object.values(z.menu).filter(v=>v.upper).length<2)continue
  const a=performance.now()
  const r=solve(project(rep,m))
  const dt=performance.now()-a
  rows.push({i:z.i,t:z.t,m,dt,...r})
  const high=Math.max(...r.constraints.map(c=>c.q.length))
  if(r.pair>r.menu.length||high>=3||dt>200)console.log(z.i,z.t,m,r.keys.length,r.pair,r.menu.length,r.constraints.length,high,dt.toFixed(2))
 }
}
writeFileSync(process.argv[3],JSON.stringify(rows)+'\n')

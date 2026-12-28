import {compare} from "./retain.mjs"
import {price,observation,normalize} from './price.mjs'
import {direct} from './reference.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {types} from '../last_source/solver.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'

export function assess(menu,unit,wide){
  const all=Object.keys(menu)
  if(!all.length)return {n:0,better:0,delta:0}
  const short=k=>count[menu[k][0]],long=k=>menu[k][1]
  const max=Math.max(...all.map(short))
  const pool=all.filter(k=>short(k)===max)
  const best=Math.max(...pool.map(long)),min=Math.min(...pool.map(long))
  const top=pool.filter(k=>long(k)===best).sort()
  const key=top.find(k=>k.endsWith('/-1'))||top[0]
  const delta=pool.includes(wide)?(best-long(wide))/unit:0
  const better=(best*pool.length-pool.reduce((s,k)=>s+long(k),0))/(pool.length*unit)
  return {key,n:pool.length,max,best,min,better,delta,tied:pool.includes(wide),unrestricted:Math.max(...all.map(long))}
}
const [src,dst,n='64',mode]=process.argv.slice(2)
prepare()
const rows=[],times=[]
function timed(f){
  const start=performance.now()
  const r=f()
  times.push(Math.round((performance.now()-start)*1000))
  return r
}
let changed=0
for(let i=0;i<Number(n);i++){
  const steps=gunzipSync(readFileSync(src+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  let chosen=false
  for(const {observation:obs,decision,mask} of steps.slice(0,-1)){
    const o=observation(obs)
    if(!o||!decision.inputs)continue
    assert.equal([...o.last].reduce((v,p)=>v|(1<<types.indexOf(p)),0),mask)
    const wide=normalize(obs,decision)
    const result=timed(()=>price(o))
    const {menu,unit,stats}=result
    const r=assess(menu,unit,wide)
    const item={i,t:obs.locked,g:o.g,wide,menu,unit,stats,...r}
    if(r.better){
      const tied=Object.keys(menu).filter(k=>count[menu[k][0]]===r.max)
      item.pairs=tied.filter(k=>menu[k][1]<r.best).map(k=>compare(result,k,r.key))
    }
    if(!chosen&&r.delta>0){
      const v=replay(obs,'',[r.key.split('/').map(Number)],false)
      item.keys=v.steps[0].keys
      assert(item.keys.length<=40)
      chosen=true
      changed++
    }
    if(mode!=='quick'){
      const ref=timed(()=>direct(o))
      const wanted=Object.fromEntries(Object.entries(ref.menu).map(([k,[m,s,l,,,u]])=>[k,[m,s,l,u]]))
      assert.deepEqual(menu,wanted,JSON.stringify({i,t:item.t,o,menu,wanted}))
      item.ref=ref.stats
    }
    rows.push(item)
  }
  if(i%8===7)console.log(i+1,rows.length,changed,rows.filter(z=>z.n>1).length,rows.filter(z=>z.better).length,rows.filter(z=>z.delta).length)
}
writeFileSync(dst+'/survey.gz',gzipSync(rows.map(z=>JSON.stringify(z)+'\n').join('')))
writeFileSync(dst+'/us.json',JSON.stringify(times)+'\n')

import {explore,grouped} from './solve.mjs'
import {price,observation,normalize} from '../exit_map/price.mjs'
import {types} from '../last_source/solver.mjs'
import {gunzipSync,gzipSync} from 'node:zlib'
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const read=f=>gunzipSync(readFileSync(f)).toString().trim().split('\n').map(JSON.parse)
const [src,dst,num='128',mode='archived']=process.argv.slice(2)
const rows=[]
const sorted=a=>[...a].sort()
function project(m,k){
  const [q,g,p,...cap]=k.split('.')
  const n=cap.reduce((a,x)=>a+Number(x).toString(2).split('1').length-1,0)
  if(m==='tempo')return q
  if(m==='height')return q+'.'+g
  if(m==='hold')return [q,g,p].join('.')
  if(m==='mass')return [q,g,p,n].join('.')
  if(m==='cap')return [q,g,...cap].join('.')
  if(m==='all')return k
  return [q,g,p,n,...Array.from({length:m},(_,i)=>cap[i]||'0')].join('.')
}
function signature(arm,m){
  return JSON.stringify(sorted(arm.endsets.keys()).map(j=>[j,sorted(new Set([...arm.endsets.get(j).keys()].map(k=>project(m,k))))]))
}
function compareGroup(group,table,wide){
  const pairs=[]
  for(const [j,x]of group.entries())for(const y of group.slice(j+1)){
    const a=table[x],b=table[y]
    const eq=['tempo','height','hold','mass','cap','all',1,2,3,4].filter(m=>signature(a,m)===signature(b,m))
    assert.equal(a.first,b.first)
    assert.deepEqual(sorted(a.endsets.keys()),sorted(b.endsets.keys()))
    const same=JSON.stringify(sorted(a.second))===JSON.stringify(sorted(b.second))
    if(eq.includes('all'))assert(same)
    pairs.push({x,y,eq,same,wide:[x,y].includes(wide),delta:a.keep-b.keep,du:a.upper-b.upper})
  }
  return pairs
}
const data=mode==='archived'?read(src+'/survey.gz'):null
const times=[]
for(let i=0;i<Number(num);i++){
  const game=read(src+'/'+String(i).padStart(2,'0')+'.jsonl.gz')
  for(const r of game.slice(0,-1)){
    const raw=r.observation,o=observation(raw)
    if(!o||!r.decision.inputs)continue
    assert.equal([...o.last].reduce((v,p)=>v|(1<<types.indexOf(p)),0),r.mask)
    const start=performance.now()
    const p=price(o),groups=grouped(p)
    const screen=performance.now()-start
    if(data)assert.deepEqual(p.menu,data[times.length].menu)
    let cost=0
    if(groups.length){
      const keys=groups.flat(),wide=normalize(raw,r.decision)
      const a=performance.now()
      const {unit,table,stats,W}=explore(o,keys)
      cost=performance.now()-a
      const result={}
      const low=explore(o,keys,{mode:'straight'}).table,high=explore(o,keys,{mode:'static'}).table
      if(mode==='forward')assert.deepEqual(explore(o,keys,{forward:true}).table,table)
      for(const [k,{first,keep,free,upper,endsets}]of Object.entries(table)){
        assert.equal(first*p.unit,p.menu[k][1]*unit)
        const l=low[k].keep,h=high[k].keep
        assert(l<=keep&&keep<=h&&low[k].first===first&&high[k].first===first)
        result[k]={first,keep,free,upper,l,h,early:[...endsets.values()].some(v=>[...v.keys()].some(id=>id.startsWith('2.')))}
      }
      const pairs=groups.flatMap(g=>compareGroup(g,table,wide))
      rows.push({i,t:raw.locked,o,wide,groups,unit,result,pairs,stats})
    }
    times.push([i,raw.locked,Math.round(1000*screen),Math.round(cost*1000)])
  }
  if(i%16===15)console.log(i+1,rows.length,rows.flatMap(z=>z.pairs).length)
}
if(data)assert.equal(times.length,data.length)
writeFileSync(dst+'/cases.jsonl',rows.map(z=>JSON.stringify(z)+'\n').join(''))
writeFileSync(dst+'/times.json',JSON.stringify(times)+'\n')

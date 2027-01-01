// Exploratory cross-check using #421's original DFS and separate backup.
// Optimize over ALL ties in the best first-slot policy, keeping its five
// early actions fixed and re-optimizing after the first new-bag reveal.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {query,group,supports} from '../hold_order/search.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {lock,matrix} from '../exit_control/paths.mjs'
import {distance} from '../lifeline/floor.mjs'
const read=k=>gunzipSync(readFileSync('blind/'+k+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const wide=read('wide')
const pop=m=>m.toString(2).replaceAll('0','').length
function union(a,extra){
  return a.length?pop(a.reduce((u,v)=>u|extra(v),0)):-1
}
// Components are full optimum, slot-one optimum, worst and best
// patch among ties, and best patch for any viable slot-one policy.
function sum(rows){
  const totals=rows[0].map((_,j)=>rows.some(v=>v[j]<0)?-1:rows.reduce((n,v)=>n+v[j],0))
  return totals
}
function opt(values){
  let full=-1,base=-1,lo=-1,hi=-1,any=-1
  for(const [f,b,l,u,a] of values){
    full=Math.max(full,f)
    any=Math.max(any,a)
    if(b>base){base=b;lo=l;hi=u}
    else if(b===base){lo=Math.min(lo,l);hi=Math.max(hi,u)}
  }
  return [full,base,lo,hi,any]
}
function compare(o,v){
  const {hits,z,pool}=query(o)
  const {H,rem}=matrix(o)
  const cache=new Map()
  function extra(v){
    if(cache.has(v.end))return cache.get(v.end)
    const [h,b,...cap]=v.end.split(','),g=+b,a=cap.map(Number)
    let mask=0
    for(const p of types)for(const f of forms[p]){
      if(f.rows[0]!==1<<H[8]||!lock(a,g,H[8],f,-1,rem-8))continue
      const n=distance(a,g,H[8],f,-1,false)
      if(n<=40)mask|=1<<types.indexOf(p)
      if(p===h&&n<=39){mask=127;break}
    }
    cache.set(v.end,mask)
    return mask
  }
  function value(rows,h,orders,t){
    if(!rows.length)return [-1,-1,-1,-1,-1]
    if(t===3){
      assert.equal(orders.length,1)
      const values=[]
      for(const a of group(rows,r=>r.path.slice(3,5).join()).values()){
        const f=union(a,extra),b=union(a.filter(r=>r.mask&z.first[h]),extra)
        values.push([f,b,...Array(3).fill(b<0?-1:f)])
      }
      return opt(values)
    }
    const next=[...group(orders,j=>z.words[j][t]).values()]
    const values=[]
    for(const a of group(rows,r=>r.path[t]).values()){
      const parts=[]
      for(const block of next){
        const mask=block.reduce((m,j)=>m|1<<j,0)
        parts.push(value(a.filter(r=>r.mask&mask),h,block,t+1))
      }
      values.push(sum(parts))
    }
    return opt(values)
  }
  const orders=z.words.map((_,j)=>j)
  const summary={}
  assert.equal(v.full.paths,hits.filter(x=>pool.includes(x.r)).length)
  for(const h of pool){
    const options=[]
    for(const [key,rows]of group(hits.filter(x=>x.r===h),a=>a.path[0])){
      if(!supports(rows,z))continue
      const tuple=value(rows,h,orders,0)
      assert(tuple[0]>=tuple[4]&&tuple[4]>=tuple[3]&&tuple[3]>=tuple[2]&&tuple[2]>=tuple[1]&&tuple[1]>=0)
      options.push([key,tuple])
    }
    assert.deepEqual(options.map(([k,v])=>[k,v[0]]).sort(([a],[b])=>a-b),v.scores[h])
    if(options.length){
      const [full,base,low,high,any]=opt(options.map(v=>v[1]))
      const r=v.choices[h]
      assert(full===r.best&&base===r.start&&low<=r.lock[3]&&high>=r.lock[3])
      summary[h]={full,base,low,high,any}
    }
  }
  return summary
}
for(const [i,windows]of read('measure').entries())if(i%4===Number(process.argv[2])){
  for(const v of windows)console.log(JSON.stringify({i,t:v.t,choices:compare(wide[i][v.t].observation,v)}))
}

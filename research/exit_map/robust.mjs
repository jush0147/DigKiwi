// Post hoc. Exact inclusion under every nonnegative world weighting.
// Worlds for one X occupy bit 10*y+R. Never form products across X.
import assert from 'node:assert/strict'
import {price,observation} from './price.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {count} from '../one_more_dig/matrix.mjs'
const bits=x=>x.toString(2).split('1').length-1
const pack=m=>m.reduce((s,v,i)=>s|(BigInt(v)<<BigInt(10*i)),0n)
function prune(arr){
  const r=[]
  for(const a of [...new Set(arr)].sort((a,b)=>bits(b)-bits(a)))
    if(!r.some(b=>(a&b)===a))r.push(a)
  return r
}
const combine=lists=>lists.reduce((a,b)=>prune(a.flatMap(v=>b.map(w=>v|w))),[0n])
function family({visible,table}){
  return table.map(block=>{
    if(!block.size)return [0n]
    const groups=[...block.values()].map(b=>[...b.byPrefix.values()])
    const m=groups[0][0].length
    if(visible){
      const any=groups.map(b=>b.map(pack).reduce((s,v)=>s|v,0n))
      return combine(Array.from({length:10},(_,h)=>{
        const col=pack(Array(m).fill(1<<h))
        return prune(any.map(a=>a&col))
      }))
    }
    return prune(groups.flatMap(b=>combine(Array.from({length:m},(_,y)=>
      prune(b.map(v=>BigInt(v[y])<<BigInt(10*y)))))))
  })
}
const sum=v=>v.reduce((s,x)=>s+x,0)
const total=f=>sum(f.map(a=>bits(a[0])))
const upper=f=>sum(f.map(a=>bits(a.reduce((s,x)=>s|x,0n))))
const covers=(f,g)=>f.every((a,i)=>a.every(x=>g[i].some(y=>(x&y)===x)))
const optimal=f=>f.map(a=>a.filter(x=>bits(x)===bits(a[0])))
const union=f=>f.map(a=>[a.reduce((s,x)=>s|x,0n)])
const [s,d]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(f)).toString().trim().split('\n').map(JSON.parse)
const out=[],special=[],stats={},positive={},cases={}
let largest=0
for(const z of read(d+'/survey.gz')){
  if(z.n<2)continue
  const raw=read(s+'/'+String(z.i).padStart(2,'0')+'.jsonl.gz')[z.t].observation
  const o=observation(raw)
  const {arms,menu}=price(o)
  const keys=Object.keys(menu).filter(k=>count[menu[k][0]]===z.max)
  const f={}
  for(const k of keys){
    const a=family(arms[k])
    assert.equal(total(a),menu[k][1])
    assert.equal(upper(a),menu[k][3])
    largest=Math.max(largest,...a.map(v=>v.length))
    f[k]=a
  }
  const pairs=[]
  for(const [j,k] of keys.entries())for(const h of keys.slice(j+1)){
    const [a,b]=menu[k][1]<=menu[h][1]?[k,h]:[h,k]
    const low=f[a],high=f[b]
    const same=total(low)===total(high)
    const ab=covers(low,high),ba=covers(high,low)
    const physical=covers(union(low),union(high))
    const safe=covers(low,optimal(high))
    assert(!safe||ab)
    assert(!ab||physical)
    const tag=same?(ab&&ba?'equal':ab||ba?'one_way':'crossing'):
        safe?'optimal':ab?'flexible':physical?'hidden':'outside'
    const id=(same?'tie_':'gain_')+tag
    stats[id]=(stats[id]||0)+1
    if(total(low)>0){
      positive[id]=(positive[id]||0)+1
      const rec=cases[id]??={games:new Set(),positions:new Set()}
      rec.games.add(z.i)
      rec.positions.add([z.i,z.t].join('.'))
    }
    pairs.push([a,b,id])
    if(z.i===102&&z.t===147&&a==='2/3/4/-1'&&b==='2/2/4/-1'||
       z.i===125&&z.t===124&&a===z.wide&&b===z.key){
      const responses=k=>Object.fromEntries([...arms[k].table[0].values()].flatMap(r=>
        [...r.byPrefix].filter(([key,[x]])=>x).map(([key,[x]])=>
          [key,[...'0123456789'].filter(t=>x>>t&1).join('')])))
      special.push({i:z.i,t:z.t,o,a,b,id,low:responses(a),high:responses(b)})
    }
  }
  out.push({i:z.i,t:z.t,f,pairs})
}
const encode=v=>JSON.stringify(v,(_,x)=>typeof x==='bigint'?String(x):x)
writeFileSync(d+'/families.jsonl',out.map(encode).join('\n')+'\n')
for(const r of Object.values(cases))for(const k of Object.keys(r))r[k]=r[k].size
writeFileSync(d+'/examples.json',JSON.stringify({stats,positive,cases,largest,special},null,2)+'\n')
console.log(stats,largest,special.length)

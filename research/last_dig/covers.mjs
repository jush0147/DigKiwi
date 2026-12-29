// Post hoc. At one specific old route, shorter word and R,S,
// retain the smallest menu of second-hole endpoints that still
// realizes every possible success for each legal X,T.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import {compile} from './cut.mjs'
import {evaluate} from './price.mjs'
import {types} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {observation} from '../exit_map/price.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import assert from 'node:assert/strict'

function minimum(family,u){
  if(family.has(u))return [u]
  const a=[...family.keys()].filter(v=>v)
  const maximal=a.filter(m=>a.every(b=>b===m||(m&~b)))
  const byBit=[]
  for(let x=u;x;x&=x-1n){
    const bit=x&-x
    byBit.push({bit,list:maximal.filter(v=>v&bit)})
  }
  byBit.sort((x,y)=>x.list.length-y.list.length)
  const memo=new Map([[0n,[]]])
  function visit(m){
    if(memo.has(m))return memo.get(m)
    const {list}=byBit.find(z=>z.bit&m)
    let best=null
    for(const b of list){
      if((b&m)===m){best=[b];break}
      const rest=visit(m&~b)
      if(!best||rest.length+1<best.length)best=[b,...rest]
    }
    memo.set(m,best)
    return best
  }
  return visit(u)
}
function tag(n,path=[]){
  if(!n.children)n.path=path
  else for(const child of n.children)tag(child,path.concat(child.move))
}
let largest=null,together=null
function compute(i,t,o){
  const rep=compile(o)
  if(!rep.tree)return
  tag(rep.tree)
  const stats={i,t,groups:0,paths:0,distinct:0,positive:0,positiveEnds:0,vectors:0,need:0,
               synergy:0,pure:0,bySize:{},max:0}
  const groups=new Map()
  function endpoint(n,j,k,s,u,c,masks){
    const ix=j*100+k
    if(!groups.has(ix))groups.set(ix,new Map())
    const group=groups.get(ix)
    const name=[s.g,types[u],types[c]??'',...s.a].join('/')
    if(group.has(name))assert.deepEqual(group.get(name),masks)
    else group.set(name,masks)
    stats.paths++
  }
  function leaf(n){
    for(const [ix,z]of groups){
      stats.groups++
      stats.distinct+=z.size
      let union=0n,none=0
      const family=new Map(),byLetter=[],byHole=Array(10).fill(0)
      for(const [name,row]of z){
        const m=row.reduceRight((acc,v)=>acc<<10n|BigInt(v),0n)
        if(!m)continue
        stats.positiveEnds++
        if(family.has(m))continue
        family.set(m,{name,row})
        union|=m
        let sum=0
        for(const [j,b]of row.entries()){
          sum+=count[b]
          byLetter[j]=Math.max(byLetter[j]||0,count[b])
        }
        for(let h=0;h<10;h++)byHole[h]=Math.max(byHole[h],row.reduce((v,b)=>v+(b>>h&1),0))
        none=Math.max(none,sum)
      }
      if(!union)continue
      stats.positive++
      stats.vectors+=family.size
      const selected=minimum(family,union),size=selected.length
      assert.equal(selected.reduce((v,b)=>v|b,0n),union)
      stats.bySize[size]=(stats.bySize[size]||0)+1
      stats.need+=size
      stats.max=Math.max(size,stats.max)
      if(size===1)continue
      let both=0
      for(let x=union;x;x&=x-1n)both++
      const letter=byLetter.reduce((a,b)=>a+b),hole=byHole.reduce((a,b)=>a+b)
      const delta=both+none-letter-hole
      if(delta>0)stats.synergy++
      const pure=both>none&&letter===none&&hole===none
      if(pure)stats.pure++
      function sample(){
        const w=rep.W[Math.floor(ix/100)]
        let pool=o.last
        for(const x of w)pool=pool.replace(x,'')||types
        return {i,t,o,path:n.path,cut:{a:n.a,g:n.g,u:n.u},w,pool,r:Math.floor(ix/10)%10,s:ix%10,
          size,scores:[none,letter,hole,both],delta,ends:Object.fromEntries(z),
          chosen:selected.map(m=>family.get(m).name)}
      }
      if(!largest||size>largest.size)largest=sample()
      if(pure&&(!together||delta>together.delta))together=sample()
    }
    groups.clear()
  }
  const {stats:base}=evaluate(o,rep,{endpoint,leaf})
  if(!stats.groups)return
  assert.equal(stats.paths,base.visits)
  return stats
}
prepare()
const [src,dest]=process.argv.slice(2)
const n=JSON.parse(readFileSync(src+'/draw.json')).seeds.length
const rows=[]
for(let i=0;i<n;i++){
  const game=gunzipSync(readFileSync(src+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  for(const {observation:raw,decision}of game.slice(0,-1)){
    const o=observation(raw)
    if(!o||!decision.inputs)continue
    const z=compute(i,raw.locked,o)
    if(z)rows.push(z)
  }
}
const sum={}
for(const z of rows)for(const [k,v]of Object.entries(z)){
  if(['i','t','max'].includes(k))continue
  if(typeof v==='object'){
    const d=sum[k]??={}
    for(const [j,u]of Object.entries(v))d[j]=(d[j]||0)+u
  }else sum[k]=(sum[k]||0)+v
}
console.log(sum,largest?.size,together?.scores)
writeFileSync(dest+'/covers.json',JSON.stringify({sum,largest,together},null,1)+'\n')
writeFileSync(dest+'/cases.gz',gzipSync(rows.map(r=>JSON.stringify(r)+'\n').join('')))

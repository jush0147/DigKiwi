import {types} from '../last_source/solver.mjs'
import {matrix,mass,normalize,enumerate,group,witness} from './paths.mjs'
import assert from 'node:assert/strict'
function shape(a,next){
  let above=0,buried=0,bars=0
  const ys=Array(10).fill(0)
  for(let j=a.length-1;j>=0;j--){
    above|=a[j]
    buried+=(above^a[j]).toString(2).split("1").length-1
    if(next!==undefined)bars+=a[j]>>next&1
    for(let x=0;x<10;x++)if(!ys[x]&&(a[j]>>x&1))ys[x]=j+1
  }
  return [buried,bars,ys.slice(1).reduce((s,v,j)=>s+Math.abs(v-ys[j]),0)]
}
export function compare(a,b){
  for(let j=0;j<a.length;j++)if(a[j]!==b[j])return a[j]-b[j]
  return 0
}
function letters(pool,n){
  if(!n)return ['']
  return [...pool].flatMap(x=>letters(pool.replace(x,'')||types,n-1).map(y=>x+y))
}
export function menus(o,w,D){
  if(o.remaining>93||o.remaining<16||!o.hold||o.garbage_rows<D+3||w.action!=='play')return []
  const z=matrix(o),out=[]
  const gs=group(z,normalize(o,w),D,D+1)
  const W=letters(z.pool,D-2)
  for(const V of gs){
    const by=new Map()
    for(const v of V){
      const k=[v.g,v.r,mass(v.a)].join()
      if(!by.has(k))by.set(k,[])
      by.get(k).push(v)
    }
    for(const E of by.values()){
      if(E.length<2||E.length>32)continue
      const h=z.H.slice(D)
      for(const e of E){
        e.s=shape(e.a,h[0])
        e.labels=''
        for(const x of W){
          const u={...e,H:h,rem:z.rem-D,q:[...z.q.slice(D+1),...x]}
          const test=enumerate(u,2,3,{extension:true})
          assert(!test.timeout)
          const can=test.found.length
          const impossible=!can&&!enumerate(u,2,3,{extension:true,loose:true}).found.length
          e.labels+=can?'Y':impossible?'N':'?'
        }
      }
      out.push({E,W})
    }
  }
  return out
}
function match(e,f){
  let n=0
  for(let i=0;i<e.labels.length;i++){
    if(e.labels[i]==='Y'&&f.labels[i]==='N')n++
    if(e.labels[i]!=='Y'&&f.labels[i]!=='N')return 0
  }
  return n
}
export function find(o,w,D){
  let pair=null,best
  for(const {E,W} of menus(o,w,D)){
    for(const pos of E)for(const neg of E){
      const n=match(pos,neg)
      if(!n)continue
      const key=[-n,Math.abs(pos.s[0]-neg.s[0]),mass(pos.a),...pos.s,...neg.s]
      if(!best||compare(key,best)<0){
        pair={D,n,W,pos,neg}
        best=key
      }
    }
  }
  return pair
}
// Only force a follow-up when the requested public word is observed.
// Every entry uses the holes already visible at the start.
export function policy(o,w){
  for(const D of [2,3,4]){
    const pair=find(o,w,D)
    if(!pair)continue
    const {pos,neg,W}=pair
    const z=matrix(o),book={},routes={}
    const L=D+1
    const good=witness(o,pos.route)
    const other=witness(o,neg.route)
    assert.deepEqual(good[0],other[0])
    for(const [i,x] of W.entries()){
      if(pos.labels[i]!=='Y')continue
      const u={...pos,H:z.H.slice(D),rem:z.rem-D,q:[...z.q.slice(L),...x]}
      const {found}=enumerate(u,2,3,{extension:true,all:true})
      const ranked=found.map(v=>[v,[-v.d,...shape(v.a,u.H[v.d]),mass(v.a)]])
      ranked.sort((a,b)=>compare(a[1],b[1]))
      const route=ranked[0][0].route
      const keys=witness(o,[...pos.route,...route],x)
      assert.deepEqual(keys.slice(0,L),good)
      book[x]=keys.slice(L)
      routes[x]=route
    }
    return {t:o.locked,pair,good,other,book,routes}
  }
  return null
}

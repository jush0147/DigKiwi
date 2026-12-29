// Post hoc. What ratio between the highest and lowest positive S
// weights can make an indispensable move uniquely best?
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {compile} from '../reveal_frontier/compile.mjs'

const [src,dest]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(src+'/'+f)).toString().trim().split('\n').map(JSON.parse)
const cases=read('queries.gz')
const out=[]
function worlds(n){
  const a=[]
  for(const [i,m]of n.mask.entries())for(let s=0;s<10;s++)if(m>>s&1)a.push(i*10+s)
  return a
}

// Best response with weight p on A and q elsewhere. Give the winning
// worlds as a witness. Both numerator and denominator are integers.
function value(n,W,A,p,q){
  function visit(node,parent){
    const rows=new Map()
    function add(id,v){
      const w=rows.get(id)
      if(!w)rows.set(id,{score:v.score,win:v.win.slice()})
      else{w.score+=v.score;w.win.push(...v.win)}
    }
    function project(ix){
      if(!parent)return '*'
      return W[Math.floor(ix/100)].slice(0,parent.t)+'/'+String(ix%100).padStart(2,'0').slice(0,parent.seen)
    }
    if(!node.children){
      for(const ix of worlds(node))add(project(ix),{score:A.has(ix)?p:q,win:[ix]})
    }else{
      const best=new Map()
      for(const c of node.children)for(const [k,v]of visit(c,node)){
        if(!best.has(k)||best.get(k).score<v.score)best.set(k,v)
      }
      for(const v of best.values())add(project(v.win[0]),v)
    }
    return rows
  }
  return visit(n,null).get('*')??{score:0,win:[]}
}
function maximal3(n){
  assert(n.seen>=1)
  let combos=[[]]
  for(let r=0;r<10;r++){
    const m=new Set()
    function walk(p){
      if(p.seen===2)m.add(p.mask[r]&1023)
      else for(const c of p.children)walk(c)
    }
    walk(n)
    const masks=[...m].filter(x=>![...m].some(y=>x!==y&&!(x&~y)))
    combos=combos.flatMap(c=>masks.map(x=>c.concat(Array.from({length:10},(_,i)=>i).filter(s=>x>>s&1).map(s=>10*r+s))))
  }
  return combos
}
function threshold(set,rivals,W){
  const A=new Set(set)
  // If a rival can match A exactly the optimum can tie for all
  // positive weights. Such a set never witnesses strict necessity.
  for(const n of rivals){
    const v=value(n,W,A,W.length*81+1,1)
    if(v.score>=(W.length*81+1)*A.size)return null
  }
  let p=1,q=1
  for(;;){
    let best={score:-1}
    for(const n of rivals){
      const v=value(n,W,A,p,q)
      if(v.score>best.score)best={...v,k:n.move}
    }
    const common=best.win.filter(w=>A.has(w)).length
    if(best.score<=p*A.size){
      return {p,q,strict:best.score<p*A.size,rival:best.k,size:set.length,b:best.win.length,common}
    }
    // A competitor can cover this entire set. Try another one.
    if(common===A.size)return null
    const x=best.win.length-common,y=A.size-common
    assert(x*q>p*y)
    p=x
    q=y
  }
}

// Against a fixed rival B we can favor ALL worlds outside B without
// helping B. Descend through exact rational breakpoints to get a lower
// bound, and return the challenger which last improved the bound.
function against(n,W,B){
  const outside=new Set(worlds(n).filter(ix=>!B.has(ix)))
  let p=W.length*81+1,q=1,previous
  for(;;){
    const {score,win}=value(n,W,outside,p,q)
    if(score===q*B.size){
      assert(previous)
      return {p,q,win:previous}
    }
    assert(score>q*B.size)
    const d=win.filter(ix=>outside.has(ix)).length
    const t=B.size-(win.length-d)
    assert(d>0&&t>=d&&p*d>t*q)
    p=t
    q=d
    previous=win
  }
}

for(const entry of read('full.gz'))if(entry.kind==='S'){
  const tests=entry.constraints.filter(c=>c.arms.length===1&&c.q.length>1)
  if(!tests.length)continue
  const {i,t}=entry
  const z=cases.find(z=>z.i===i&&z.t===t)
  const {tree,W}=compile(z.o)
  const eligible=tree.children.filter(n=>entry.keys.includes(n.move))
  for(const {arms}of tests){
    const k=entry.keys[arms[0]],a=eligible.find(n=>n.move===k)
    const rivals=eligible.filter(n=>n!==a)
    const uniform=value(a,W,new Set(),1,1)
    const other=Math.max(...rivals.map(n=>z.menu[n.move].legal[2]))
    assert.equal(uniform.score,z.menu[k].legal[2])
    const complete=worlds(a)
    let sets,method,bound
    if(complete.length===uniform.score){
      sets=[complete]
      method='saturated'
    }else if(z.o.g===3){
      sets=maximal3(a)
      method='all maximal'
    }else if(uniform.score===other){
      const rival=rivals.find(n=>z.menu[n.move].legal[2]===other)
      bound=against(a,W,new Set(value(rival,W,new Set(),1,1).win))
      sets=[bound.win]
      method='fixed rival'
    }else{
      sets=[uniform.win]
      method='uniform optimum'
    }
    const all=sets.map(s=>threshold(s,rivals,W)).filter(Boolean)
    assert(all.length,[i,t,k].join('/'))
    const best=all.reduce((a,b)=>b.strict||b.p*a.q<a.p*b.q?b:a)
    assert(best.strict===(uniform.score>other))
    // At 1 the lower bound is automatic. Above 1 we need ALL maximal sets.
    if(method==='uniform optimum')assert.equal(best.p,best.q)
    if(bound)assert.equal(bound.p*best.q,best.p*bound.q)
    out.push({i,t,k,unit:z.unit,score:uniform.score,other,method,tested:sets.length,...best})
  }
}
console.log('sensitivity',out.length,[1,2,4,8,16,32].map(x=>out.filter(v=>v.strict||v.p<x*v.q).length))
writeFileSync(dest+'/ratios.json',JSON.stringify(out,null,1)+'\n')

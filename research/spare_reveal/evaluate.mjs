// Counterfactual timing of observations for a single public board.
// Share the exact opening geometry and terminal masks across information sets.
import {compile} from '../cover_stop/prefix.mjs'
import {engine} from '../cover_stop/tail.mjs'
import {weight} from '../hidden_price/routes.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'

const counts=Array.from({length:1024},(_,m)=>m.toString(2).split('1').length-1)
const mass=counts.map((v,m)=>2*v-(m&1)-(m>>9))
const scale=r=>weight(r)*272/(18-weight(r))
const put=(map,id,x)=>{
  if(!map.has(id)){map.set(id,x.slice());return}
  const prev=map.get(id)
  for(let j=0;j<x.length;j++)prev[j]+=x[j]
}
export const names=['early','pass','r','holes','word','wordR','full','passJoint','joint','k1','k2','k3','k4','k5']
const columns=[0,1,2,3,4,5,6,7,8,9]
function menu(rows){
  // Each row is the late probability mass by action in one new history.
  const n=rows[0].length
  assert(n>=1&&n<=5)
  const scores=Array(5).fill(0)
  for(let i=1;i<1<<n;i++){
    let sum=0
    for(const row of rows){
      let best=0
      for(let j=0;j<n;j++)if(i>>j&1)best=Math.max(best,row[j])
      sum+=best
    }
    const k=counts[i]-1
    scores[k]=Math.max(scores[k],sum)
  }
  for(let i=1;i<5;i++)scores[i]=Math.max(scores[i],scores[i-1])
  return scores
}

export function evaluate(o,trace=null){
  const rep=compile(o),{tree,W,G,H,q}=rep
  const unit=W.length*(18-weight(H.at(-1)))*272
  const stats={...rep.stats,events:0,letters:0,groups:[0,0,0,0,0]}
  const meta={t:o.locked,g:G,unit,stats}
  if(!tree)return {...meta,head:[],best:names.map(()=>0)}
  const tail=engine(rep)
  const spans=W[0].split('').map((_,t)=>W.filter(w=>w.startsWith(W[0].slice(0,t))).length)
  const seq=W.map(w=>q.join('')+w)
  function masks(n){
    if(n.masks)return n.masks
    const all=n.masks=new Map()
    function merge(key,e,l){
      if(!l)return
      const z=all.get(key)
      if(z){z[0]|=e;z[1]|=l}
      else all.set(key,[e,l])
    }
    if(n.children){
      for(const c of n.children)for(const [key,[e,l]]of masks(c))merge(key,e,l)
    }else{
      for(const [j,w]of seq.entries()){
        const t=n.t,z=tail(n,w[t],w[t+1],w[t+2],'exact')
        for(const r of columns)merge(10*j+r,z.early[r],z.low[r])
      }
    }
    return all
  }
  function price(letters,holes){
    const full=letters&&holes===2
    const size=full?8:3
    // Holes and letters admitted on a pure-dig clock, with optional
    // acceleration when the player's actual observations advance faster.
    function group(n){
      const pure=Math.max(0,n.d+3-G)
      const seen=Math.min(2,n.g+n.d-G,Math.max(pure,holes))
      const span=spans[letters?n.t:n.d]||1
      return {seen,complete:seen===2&&span===1,
        id:k=>k-k%(100*span)+k%100-k%10**(2-seen)}
    }
    const root=group(tree)
    function solve(n,parent,first,stem){
      const own=group(n)
      const focus=full&&first&&!parent.complete
      const out=new Map()
      if(own.complete&&!focus){
        for(const [id,[e,l]]of masks(n)){
          const r=id%10
          function add(s,x,y){
            const v=[x,y,x+y]
            if(full)v.push(y,y,y,y,y)
            put(out,parent.id(10*id+s),v)
          }
          if(parent.seen<2)add(0,scale(r)*mass[e],scale(r)*mass[l])
          else for(const s of columns)if(l>>s&1){
            const y=scale(r)*weight(s)
            add(s,(e>>s&1)*y,y)
          }
        }
        return out
      }
      assert(n.children)
      const children=n.children.map(c=>solve(c,own,c.t>c.d&&n.t===n.d,trace?[...stem,c.move]:null))
      const best=new Map()
      for(const map of children)for(const [id,v]of map){
        let z=best.get(id)
        if(!z)best.set(id,v.slice())
        else for(let j=0;j<size;j++)z[j]=Math.max(z[j],v[j])
      }
      if(focus){
        // Fix the menu before observing this lock's new signals. After
        // choosing the next placement the player can use all observations.
        assert(n.d<G&&n.t===n.d+1)
        const by=new Map()
        for(const [id,v]of best){
          assert(v[0]===0&&v[1]===v[2])
          const key=parent.id(id)
          if(!by.has(key))by.set(key,new Map())
          by.get(key).set(id,children.map(m=>m.get(id)?.[1]||0))
        }
        for(const [key,rows]of by){
          const s=menu([...rows.values()])
          stats.groups[s.indexOf(s[4])]++
          stats.events++
          if(s[0]<s[4]&&(spans[n.d]||1)>1)stats.letters++
          out.set(key,[0,s[4],s[4],...s])
          if(trace&&s[0]<s[4])trace.push({stem,key,s,moves:n.children.map(c=>c.move),rows:[...rows]})
        }
      }else for(const [id,v]of best)put(out,parent.id(id),v)
      return out
    }
    return tree.children.map(n=>solve(n,root,n.d===0,trace?[n.move]:null).get(0)||Array(size).fill(0))
  }
  const [p,r,h,w,x,f]=[price(false,0),price(false,1),price(false,2),price(true,0),price(true,1),price(true,2)]
  const head=[]
  for(const [i,n]of tree.children.entries()){
    const e=p[i][0],l=f[i][1]
    for(const v of [p,r,h,w,x,f])assert(v[i][0]===e)
    if(!l)continue
    const v=[e,p[i][1],r[i][1],h[i][1],w[i][1],x[i][1],l,p[i][2],f[i][2],...f[i].slice(3)]
    assert(v.length===names.length)
    assert(e<=v[1]&&v[1]<=v[2]&&v[2]<=v[3]&&v[3]<=l)
    assert(v[1]<=v[4]&&v[4]<=v[5]&&v[5]<=l&&v[2]<=v[5])
    assert(v[1]<=v[9]&&v[13]===l&&l<=unit)
    assert(v[7]<=v[8]&&v[7]<=e+v[1]&&v[8]<=e+l)
    head.push([n.move,v])
  }
  const best=names.map((_,k)=>Math.max(0,...head.map(([m,v])=>v[k])))
  Object.assign(stats,rep.stats)
  return {...meta,head,best}
}
if(import.meta.filename===process.argv[1]){
  const obs=JSON.parse(readFileSync(0,'utf8'))
  console.log(JSON.stringify(obs.map(o=>evaluate(o))))
}

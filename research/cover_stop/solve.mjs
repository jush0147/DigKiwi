import {compile} from './prefix.mjs'
import {engine} from './tail.mjs'
import {weight} from '../hidden_price/routes.mjs'
const mass=Array.from({length:1024},(_,m)=>2*m.toString(2).split('1').length-2-(m&1)-(m>>9))
const scale=r=>272*weight(r)/(18-weight(r))
const key=(j,r,h)=>100*j+10*r+h
const cols=[0,1,2,3,4,5,6,7,8,9]
const bits=(m,i)=>(m>>i)&1
function group(n,G,spans){
  const seen=Math.min(2,n.g+n.d-G),span=spans[n.t]||1
  if(seen===2&&span===1)return null
  return {seen,id:k=>k-k%(100*span)+k%100-k%10**(2-seen)}
}
function add(map,k,row){
  let z=map.get(k)
  if(!z)map.set(k,row.slice())
  else for(let i=0;i<row.length;i++)z[i]+=row[i]
}
// Scores in a block are [tight, late without prep immediately before R,
// late lower, late upper, summed objectives when budget disclosed at 1..G].
function scorer(rep,full){
  const {G,W,q}=rep
  const tail=engine(rep)
  const spans=W[0].split('').map((_,i)=>W.filter(w=>w.startsWith(W[0].slice(0,i))).length)
  const seq=W.map(w=>q.join('')+w)
  const root=group(rep.tree,G,spans)
  const size=full?4+G:4
  function run(arm,mode){
    function merge(n,all){
      if(n.children){
        for(const c of n.children)merge(c,all)
        return
      }
      for(let j=0;j<W.length;j++){
        const t=n.t,Q=seq[j],z=tail(n,Q[t],Q[t+1],Q[t+2],mode)
        for(const r of cols){
          if(!z.high[r])continue
          const id=10*j+r
          let cur=all.get(id)
          if(!cur)all.set(id,cur=[0,0,0,0])
          cur[0]|=z.early[r]
          cur[1]|=z.base[r]
          cur[2]|=z.low[r]
          cur[3]|=z.high[r]
        }
      }
    }
    function visit(n,parent){
      const own=group(n,G,spans)
      const out=new Map()
      if(!own){
        const masks=new Map()
        merge(n,masks)
        for(const [id,m] of masks){
          const r=id%10,j=(id-r)/10
          function put(h,a){
            if(full)for(let t=1;t<=G;t++)a.push(a[0]+a[2])
            add(out,parent.id(key(j,r,h)),a)
          }
          if(parent.seen===2){
            for(const h of cols)if(bits(m[3],h))put(h,m.map(k=>scale(r)*weight(h)*bits(k,h)))
          }else put(0,m.map(k=>scale(r)*mass[k]))
        }
        return out
      }
      const best=new Map()
      for(const c of n.children)for(const [id,v]of visit(c,own)){
        const prev=best.get(id)
        if(!prev)best.set(id,v)
        else for(let i=0;i<size;i++)prev[i]=Math.max(prev[i],v[i])
      }
      for(const [id,v] of best){
        if(full)for(let j=1;j<=Math.min(n.t,G);j++)v[3+j]=v[0]+v[2]
        add(out,parent.id(id),v)
      }
      return out
    }
    return visit(arm,root).get(0)||Array(size).fill(0)
  }
  return run
}
export function evaluate(o,mode='exact'){
  const rep=compile(o),{tree,W,G,H,stats}=rep
  const unit=W.length*(18-weight(H.at(-1)))*272
  const result={t:o.locked,g:G,unit,stats}
  if(!tree)return {...result,move:null,status:'empty',head:[],refined:[]}
  const choose=mode==='choose',price=scorer(rep,mode==='exact'||mode==='eager')
  const head=tree.children.map(n=>[n.move,price(n,choose?'bound':mode)])
  const refined=[]
  let move=null,status=choose?'bound':'full'
  // Retain a maximizing positive action even under ties. If all upper
  // bounds are zero, report the same null as an empty prefix tree.
  while(true){
    let best=0,high=0,at=-1
    for(const [k,v] of head)if(v[2]>best){best=v[2];move=k}
    for(const [i,[k,v]]of head.entries())if(k!==move&&v[3]>high){high=v[3];at=i}
    if(high<=best)break
    if(!choose)throw Error('open interval in exact mode')
    const a=head[at][1],b=price(tree.children[at],'exact')
    if(a[0]!==b[0]||a[1]!==b[1]||a[2]>b[2]||a[3]<b[2])throw Error('interval failure')
    refined.push([head[at][0],a])
    head[at][1]=b
    status='refined'
  }
  return {...result,move,status,head:head.filter(x=>x[1][3]),refined}
}

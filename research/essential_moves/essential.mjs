// Universal preservation of the attainable R/S events under public play.
import assert from 'node:assert/strict'
import {bit,diagram,improve} from './diagram.mjs'

// Even ids are R, odd ids S. World = 100*word + 10*R + S.
export function decode(W,v){
  const i=Math.floor(v/2)
  return [W[Math.floor(i/100)],Math.floor(i/10)%10,i%10,v%2?'S':'R']
}

export function project({W,tree},kind='both',{physical=false,reverse=false}={}){
  const size=W.length*200
  const nodes=tree?.children.filter(n=>kind==='both'||n.mask.some(v=>v&1023))||[]
  const keys=nodes.map(n=>n.move)
  const stats={variables:0,bdd:0,clusters:0}
  if(!nodes.length)return {keys,stats,signatures:new Map()}
  const span=[]
  for(let t=0;t<=W[0].length;t++)span[t]=W.filter(w=>w.startsWith(W[0].slice(0,t))).length
  const unit=span[1]||1,convert=k=>reverse?size-1-k:k
  const all=(1n<<BigInt(keys.length))-1n
  let collected=new Map([[all,[]]])
  for(let x=0;x<W.length;x+=unit){
    const {clause,merge,images,size:order}=diagram()
    // Return an OR of unmet individual obligations within each block.
    function absent(parent,child,group){
      const rows=new Map()
      for(let i=x*10;i<(x+unit)*10;i++){
        const diff=parent.mask[i]&~child.mask[i]
        if(!diff)continue
        for(let s=0;s<10;s++)if(s!==i%10){
          const r=kind==='both'&&(diff&1024),b=diff>>s&1
          if(!r&&!b)continue
          const ix=10*i+s,id=group(ix)
          if(!rows.has(id))rows.set(id,[])
          const row=rows.get(id)
          if(r)row.push(convert(2*ix))
          if(b)row.push(convert(2*ix+1))
        }
      }
      for(const [id,row]of rows)rows.set(id,clause(reverse?row.reverse():row))
      return rows
    }
    function or(m,id,f){m.set(id,merge(0,m.get(id)||0,f))}
    function failure(n){
      const step=span[n.t]||1,seen=n.seen
      if(!n.children||(step===1&&seen===2))return new Map()
      const stride=step*100
      const group=k=>k-k%stride+(seen===0?0:seen===1?k%100-k%10:k%100)
      let allFail
      for(const child of n.children){
        const m=absent(n,child,group)
        for(const [id,f]of failure(child))or(m,group(id),f)
        if(!allFail)allFail=m
        else for(const [id,f]of allFail){
          if(m.has(id))allFail.set(id,merge(1,f,m.get(id)))
          else allFail.delete(id)
        }
        if(!allFail.size)return allFail
      }
      return allFail
    }
    const roots=nodes.map(n=>{
      let root=absent(tree,n,()=>0).get(0)||0
      if(!physical)for(const f of failure(n).values())root=merge(0,root,f)
      return root
    })
    for(let i=x*10;i<(x+unit)*10;i++){
      const m=tree.mask[i]
      if(m)stats.variables+=(kind==='both'?9:0)+(m&1023).toString(2).split('1').length-1
    }
    const {out,clusters}=images(roots)
    assert(out.has(all))
    const next=new Map()
    for(const [a,path]of collected)for(const [b,q]of out)if(a&b)improve(next,a&b,path.concat(q.map(convert)))
    collected=next
    stats.clusters+=clusters
    stats.bdd+=order()
  }
  return {keys,stats,signatures:collected}
}

// A retained action set must hit every nonempty achievable signature.
// Branch only on the first unhit minimal set. Also return two lower
// comparisons: the required singletons and a pairwise-only reduction.
export function solve({keys,signatures,stats}){
  const bits=keys.map((_,i)=>bit(i))
  const indices=m=>keys.map((_,i)=>i).filter(i=>m&bits[i])
  const count=m=>indices(m).length
  const masks=[...signatures.keys()].sort((a,b)=>count(a)-count(b)||(a<b?-1:1))
  const cuts=[]
  for(const m of masks)if(!cuts.some(x=>(m&x)===x))cuts.push(m)
  let chosen=(1n<<BigInt(keys.length))-1n,best=keys.length
  function hit(m,k){
    if(k>=best)return
    const a=cuts.find(v=>!(v&m))
    if(!a){best=k;chosen=m;return}
    for(const x of bits)if(x&a)hit(m|x,k+1)
  }
  hit(0n,0)
  const dom=bits.map(a=>masks.reduce((z,m)=>a&m?z&m:z,(1n<<BigInt(keys.length))-1n))
  const pair=dom.filter((v,i)=>!dom.some((u,j)=>(v&bits[j])&&(u!==v||j<i))).length
  // Every new cut has a shortest concrete request witnessing necessity.
  const constraints=cuts.map(m=>({arms:indices(m),q:signatures.get(m)}))
  assert(pair>=best&&cuts.every(m=>m&chosen))
  return {keys,stats,images:masks.length,menu:indices(chosen),pair,constraints}
}

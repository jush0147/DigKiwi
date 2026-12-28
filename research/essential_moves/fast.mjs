// Quick, two-sided certificate. No symbolic search when the minimal
// sets implied by saturated alternatives all have matching witnesses.
import {bit} from './diagram.mjs'
import {solve,project} from './essential.mjs'

// Can a common public policy meet every physical event in 'target'?
// A positive R bit here requires every S column for this R and word.
export function covers(n,target,W,joint){
  const span=W[0].split('').map((_,t)=>W.filter(w=>w.startsWith(W[0].slice(0,t))).length)
  const filter=joint?2047:1023
  function go(node){
    const step=span[node.t]||1,seen=node.seen
    if(!node.children||(step===1&&seen===2))return new Set()
    const stride=step*100
    const group=k=>k-k%stride+(seen===0?0:seen===1?k%100-k%10:k%100)
    let fail
    for(const c of node.children){
      const bad=new Set()
      for(const id of go(c))bad.add(group(id))
      for(let j=0;j<target.length;j++){
        const diff=target[j]&~c.mask[j]&filter
        if(!diff)continue
        const id=group(j*10)
        if(seen<2)bad.add(id)
        else for(let s=0;s<10;s++)if(s!==j%10&&((diff&1024)||(diff>>s&1)))bad.add(id+s)
      }
      if(!fail)fail=bad
      else for(const id of fail)if(!bad.has(id))fail.delete(id)
      if(!fail.size)break
    }
    return fail
  }
  return !go(n).size
}

export function select(rep,output,kind='both'){
  const joint=kind==='both'
  const nodes=rep.tree?.children.filter(n=>joint||output[n.move].upper)||[]
  const keys=nodes.map(n=>n.move),bits=keys.map((_,i)=>bit(i))
  const full=(1n<<BigInt(keys.length))-1n
  const saturated=keys.map(k=>{
    const v=output[k]
    return joint?v.first===v.firstUpper&&v.keep===v.upper:v.free===v.upper
  })
  const eligible=nodes.map(()=>full)
  const singles=new Map()
  function see(m,id){
    if(!m)return
    if(!singles.has(m))singles.set(m,id)
  }
  if(nodes.length)for(const [j,t]of rep.tree.mask.entries()){
    if(!t)continue
    const can=Array(11).fill(0n)
    for(const [i,node]of nodes.entries()){
      let mask=node.mask[j]
      while(mask){
        const k=31-Math.clz32(mask)
        can[k]|=bits[i]
        mask^=1<<k
      }
    }
    for(let s=0;s<10;s++)if(s!==j%10){
      const p=(10*j+s)*2
      if(joint)see(can[10],p)
      see(can[s],p+1)
    }
  }
  for(const m of singles.keys())for(const [j,b]of bits.entries())if(m&b)eligible[j]&=m
  // Safe(a) contains a and every first move able to cover all
  // physical wins of a jointly. Physical inclusion is necessary.
  const safe=bits.map((b,i)=>{
    let mask=b
    for(const [j,y]of bits.entries())if(j!==i&&(eligible[i]&y)){
      if(saturated[j]||covers(nodes[j],nodes[i].mask,rep.W,joint))mask|=y
    }
    return mask
  })
  const low=[...new Set(safe)].filter(m=>!safe.some(q=>q!==m&&(q&m)===q))
  const early=[]
  for(const m of low){
    let q,method
    if(singles.has(m)){
      q=[singles.get(m)]
      method='individual'
    }else{
      // A saturated move can require its entire upper union.
      const j=safe.findIndex((a,i)=>a===m&&saturated[i])
      if(j<0){
        const x=solve(project(rep,kind))
        return {keys,menu:x.menu,constraints:x.constraints,route:'diagram',stats:x.stats}
      }
      q=[]
      for(const [i,x]of nodes[j].mask.entries())if(x){
        for(let s=0;s<10;s++)if(i%10!==s){
          const p=2*(10*i+s)
          if(x>>s&1)q.push(p+1)
          else if(joint)q.push(p)
        }
      }
      method='joint'
    }
    early.push({arms:keys.map((_,i)=>i).filter(i=>bits[i]&m),q,method})
  }
  // The minimal sets are disjoint here, since any shared member of
  // distinct safe sets has its own safe set contained in both.
  return {keys,menu:early.map(z=>z.arms[0]),constraints:early,route:'direct'}
}

// Sets of states, not sets of words. At a reveal each child can choose
// independently. At an action exactly one physical successor must work.
const bit=i=>1n<<BigInt(i)
const universe=n=>bit(n)-1n
export function intersect(families,stats,limit=Infinity){
  families.sort((a,b)=>a.size-b.size)
  let s=families[0]
  for(const f of families.slice(1)){
    const out=new Set()
    stats.meets+=s.size*f.size
    if(s.size*f.size>limit)throw Error('size '+s.size+' x '+f.size)
    for(const l of s)for(const r of f)out.add(l&r)
    s=out
  }
  return s
}
export function compile(data,{limit=Infinity}={}){
  const {tree,sizes,width}=data
  const full=tree.map(layer=>universe(layer.length))
  const stats={meets:0,peak:Array(5).fill(0)}
  const cache=tree.map(()=>new Map())
  const basis=Array.from({length:5},()=>new Set())
  const succ=tree.slice(0,5).map(l=>l.map(({actions})=>actions.reduce((s,a)=>s|bit(a.to),0n)))
  function project(m,t){
    if(cache[t].has(m))return cache[t].get(m)
    let out=0n
    const a=succ[t]
    for(let j=0;j<a.length;j++)if(m&a[j])out|=bit(j)
    cache[t].set(m,out)
    return out
  }
  const last=tree[5].map(({values},i)=>({values,b:bit(i)}))
  function collect(t,i){
    if(t===5){
      const r=[full[t],0n,0n,0n,0n]
      const a=bit(i)
      for(const {values,b} of last)for(let k=0;k<4;k++){
        if(values[k]&a)r[k+1]|=b
        else break
      }
      return new Set(r)
    }
    const items=[]
    for(let j=0;j<sizes[t+1];j++)items.push(collect(t+1,i*sizes[t+1]+j))
    const m=intersect(items,stats,limit)
    for(const v of m)basis[t].add(v)
    stats.peak[t]=Math.max(stats.peak[t],m.size)
    if(!t)return m
    return new Set([...m].map(v=>project(v,t)))
  }
  const root=Array.from({length:sizes[0]},(_,j)=>collect(0,j))
  stats.distinct=cache.map(c=>c.size)
  return {root,stats,basis}
}

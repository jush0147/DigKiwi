// Explicit public Bellman recurrence, reading only leaf bits.
// Use integer indices, cache each revealed word's first matching index.
export function direct({tree,W,unit},mode='legal'){
  const first=[]
  for(let t=0;t<=W[0].length;t++){
    const table=new Map()
    first.push(W.map((w,j)=>{
      const prefix=w.slice(0,t)
      if(!table.has(prefix))table.set(prefix,j)
      return table.get(prefix)
    }))
  }
  const base=unit+1,output={}
  function group(p){
    const n=mode==='late'?0:mode==='early'?2:mode==='first'?Math.min(p.seen,1):p.seen
    const ids=mode==='letters'?null:first[p.t]
    return ix=>100*(ids?ids[Math.floor(ix/100)]:Math.floor(ix/100))+
      (n===2?ix%100:n===1?ix%100-ix%10:0)
  }
  function solve(p,to){
    const result=new Map()
    function add(i,a,b){
      const id=to(i)
      const v=result.get(id)
      if(v){v[0]+=a;v[1]+=b}
      else result.set(id,[a,b])
    }
    if(!p.children){
      for(let j=0;j<p.mask.length;j++){
        const mask=p.mask[j]
        if(!mask)continue
        for(let s=0;s<10;s++)if(s!==j%10){
          const win=mask>>s&1
          add(10*j+s,base+win,win)
        }
      }
    }else{
      const best=new Map(),own=group(p)
      for(const child of p.children)for(const [id,v]of solve(child,own)){
        const old=best.get(id)
        if(!old)best.set(id,v)
        else{
          old[0]=Math.max(old[0],v[0])
          old[1]=Math.max(old[1],v[1])
        }
      }
      for(const [id,[a,b]]of best)add(id,a,b)
    }
    return result
  }
  for(const node of tree?.children||[]){
    const [a,b]=solve(node,()=>0).get(0)
    output[node.move]=[Math.floor(a/base),a%base,b]
  }
  return output
}

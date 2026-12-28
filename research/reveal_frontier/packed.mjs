// Stronger comparison after the trial. Ordinary public values, with the
// same permission to stop at full information and count a row at once.
import {count} from '../one_more_dig/matrix.mjs'
export function packed({tree,W,unit}){
  const size=W[0].length
  const span=Array.from({length:size+1},(_,t)=>W.filter(w=>w.startsWith(W[0].slice(0,t))).length)
  const base=unit+1,output={}
  function add(m,k,a,b){
    const p=m.get(k)
    if(p){p[0]+=a;p[1]+=b}
    else m.set(k,[a,b])
  }
  function values(n,to,seen){
    const step=span[n.t]||1
    const result=new Map()
    if(step===1&&n.seen===2){
      for(let i=0;i<n.mask.length;i++){
        const v=n.mask[i]
        if(!v)continue
        const id=to(10*i)
        if(seen===2){
          for(let s=0;s<10;s++)if(s!==i%10){
            const b=v>>s&1
            add(result,id+s,base+b,b)
          }
        }else{
          const b=count[v&1023]
          add(result,id,9*base+b,b)
        }
      }
    }else{
      const stride=step*100
      const own=k=>k-k%stride+(n.seen===0?0:n.seen===1?k%100-k%10:k%100)
      const best=new Map()
      for(const child of n.children)for(const [id,v]of values(child,own,n.seen)){
        const old=best.get(id)
        if(old){
          old[0]=Math.max(old[0],v[0])
          old[1]=Math.max(old[1],v[1])
        }else best.set(id,v)
      }
      for(const [k,[a,b]]of best)add(result,to(k),a,b)
    }
    return result
  }
  for(const node of tree?.children||[]){
    const [a,b]=values(node,()=>0,0).get(0)
    output[node.move]=[Math.floor(a/base),a%base,b]
  }
  return output
}

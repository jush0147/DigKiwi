// Upper bound on the *set of last letters*, tracking both supply
// and up to three original cap rows. Ignore entry, spawn and support.
import {forms,types} from '../last_source/solver.mjs'

const field=1023,unit=2**30,lower=unit-1
function packed(a,offset){
  return (a[offset]|(a[offset+1]<<10)|(a[offset+2]<<20))&lower
}
const drops=Array.from({length:10},(_,h)=>[...types].map(p=>
  forms[p].filter(f=>f.rows[0]===1<<h).map(f=>packed(f.rows,1))))
const preps=[...types].map(p=>[0,...new Set(forms[p].flatMap(f=>
  [0,1,2].map(y=>packed(f.rows,-y))))])
function clear(v,r){
  for(let j=r-1;j>=0;j--){
    const shift=10*j
    if((v>>shift&field)!==field)continue
    const high=(v>>>(shift+10))<<shift
    v=high|(v&((1<<shift)-1))
    r--
  }
  return unit*r+v
}

export function projected(H,queue,draws,all,stats,tick){
  const memo=new Map()
  function solve(i,d,held,code){
    if(d===H.length||code<unit)return all
    const key=((i*8+d)*7+held)*(4*unit)+code
    const found=memo.get(key)
    if(found!==undefined)return found
    stats.abstract++
    if(tick&&!(stats.abstract&31))tick()
    const r=code>>>30,a=code&lower,h=H[d]
    let out=0
    if(i===6){
      for(const f of drops[h][held])if(!(f&a)){out=all;break}
      if(!out)for(const p of draws)for(const f of drops[h][p])
        if(!(f&a)){out|=1<<p;break}
    }else{
      const cur=queue[i],free=7-i>H.length-d
      const kept=(1<<(10*r))-1
      for(let j=0;j<(held===cur?1:2);j++){
        const p=j?held:cur,saved=j?cur:held
        for(const dig of free?[1,0]:[1]){
          for(const f of dig?drops[h][p]:preps[p]){
            if(f&a)continue
            out|=solve(i+1,d+dig,saved,clear((f&kept)|a,r))
            if(out===all)break
          }
          if(out===all)break
        }
        if(out===all)break
      }
    }
    memo.set(key,out)
    return out
  }
  return (a,i,d,held,rows)=>{
    const mask=(1<<(10*rows))-1
    return solve(i,d,held,rows*unit+(packed(a,0)&mask))
  }
}

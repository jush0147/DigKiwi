// The six hypothetical physical sources at the five-lock boundary.
// Bit order is lexicographic in IOTSZJL with conditional bag resets.
import {types} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {layout} from '../conditional_covers/graph.mjs'

const cache=new Map()
export function supply(mask){
  if(cache.has(mask))return cache.get(mask)
  const {width}=layout(mask)
  const all=(1n<<BigInt(width[0]))-1n
  const cells=()=>Array(7).fill(0n)
  const current=Array.from({length:6},cells)
  const seen=Array.from({length:6},()=>Array.from({length:7},()=>[all,0n,0n,0n,0n,0n,0n]))
  const totals=new Int8Array(7)
  function build(i,pool,start){
    const n=width[i+1],chunk=(1n<<BigInt(n))-1n
    let j=start
    for(let p=0;p<types.length;p++)if(pool>>p&1){
      const m=chunk<<BigInt(j)
      current[i][p]|=m
      totals[p]++
      for(let k=0;k<7;k++){
        if(totals[k])seen[i][k][1]|=m
        if(totals[k]===2)seen[i][k][2]|=m
      }
      if(i<5)build(i+1,(pool^(1<<p))||127,j)
      totals[p]--
      j+=n
    }
    if(count[pool]*n!==width[i])throw Error('bag length')
  }
  build(0,mask,0)
  const value={seen,current,all}
  cache.set(mask,value)
  return value
}
export function reset(){cache.clear()}

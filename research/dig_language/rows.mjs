// Project onto the r lowest ORIGINAL ordinary rows. End markers matter.
// Cleared records disappear. Do not replace them by artificial empty rows.
import {forms} from '../last_source/solver.mjs'
const full=1023
const all=Object.values(forms).flat()
const footprints=Array.from({length:10},(_,x)=>all.filter(f=>f.rows[0]===1<<x).map(f=>f.rows.slice(1)))
function pack(rows,r){
  let word=0
  for(let i=r-1;i>=0;i--)word=word*1024+(rows[i]||0)
  return word
}
const digs=Array.from({length:4},(_,r)=>footprints.map(fs=>[...new Set(fs.map(f=>pack(f,r)))]))
const prep=Array.from({length:4},(_,r)=>{
  const masks=new Set()
  for(const f of all)for(let y=0;y<r;y++)masks.add(pack(f.rows,r-y)*1024**y)
  return [...masks]
})
function compact(word,r){
  let n=0,out=0
  for(let j=0;j<r;j++){
    const m=word&full
    if(m!==full)out|=m<<(10*n++)
    word>>>=10
  }
  return out+n*2**30
}

// Optimistic reachability with unrestricted supply and no motion.
// To reach any positive payoff first reach six. Beyond that we can
// only rule out the next dig, since it pays immediately.
export function projection(pos,depth=3){
  if(![1,2,3].includes(depth))throw Error('use one through three rows')
  const H=[...pos.h].map(Number)
  const memo=Array.from({length:27},()=>new Map())
  const stats={tests:0,cut:0,states:0}
  function possible(d,k,code){
    const r=code>>>30,b=code&0x3fffffff
    if(!r)return true
    const map=memo[d*3+k]
    if(map.has(code))return map.get(code)
    stats.states++
    for(const m of digs[r][H[d]]){
      if(m&b)continue
      if(d>=5||possible(d+1,k,compact(m|b,r))){
        map.set(code,true)
        return true
      }
    }
    // A non-dig above the retained rows has no effect in this relaxation.
    if(k)for(const m of prep[r])if(!(m&b)&&possible(d,k-1,compact(m|b,r))){
      map.set(code,true)
      return true
    }
    map.set(code,false)
    return false
  }
  function filter(a,d,left){
    stats.tests++
    const ok=possible(d,left,depth*2**30+pack(a,depth))
    if(!ok)stats.cut++
    return ok
  }
  return {stats,filter}
}

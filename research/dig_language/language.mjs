// Search the physical placements once across all future sources.
// Only call after lock five, when the six needed sources are visible.
import {types,forms} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {spawn,place,open} from '../first_split/engine.mjs'
import {graph} from '../conditional_covers/graph.mjs'
import {solver} from '../physical_sharing/reverse.mjs'
import {supply} from './supply.mjs'

const pieces=[...types]
const holes=Array.from({length:10},(_,x)=>pieces.map(p=>forms[p].filter(f=>f.rows[0]===1<<x)))
const runs=count.map((n,m)=>m.toString(2).padStart(10,'0').split('1').reduce((s,r)=>s+Math.ceil(r.length/4),0))
const none=[0n,0n,0n,0n]
export function language(pos,{query,filter=null}){
  const H=[...pos.h].map(Number)
  const {seen,current,all}=supply(pos.mask)
  const used=new Int8Array(7)
  const stats={roots:0,calls:0,expanded:0,pruned:0,edges:0,checks:0}
  function walk(a,g,i,d,words){
    stats.calls++
    const x=H[d],left=d-i-3
    if(d===9||i===6)return none
    let need=0
    for(let j=0;a[j]>>x&1;j++){
      need+=10-count[a[j]]
      if(need>4*left||runs[a[j]]>left)return none
    }
    if(filter&&!filter(a,d,left)){stats.pruned++;return none}
    stats.expanded++
    // Source must spawn even when immediately swapped out.
    if(g+a.length>=20)for(let p=0;p<7;p++)
      if(!spawn(a,g,x,pieces[p]))words&=~current[i][p]
    const must=left===1&&(a[0]>>x&1)
    const out=none.slice()
    for(let p=0;p<7;p++){
      const supplyMask=words&seen[i][p][used[p]+1]
      if(!supplyMask||!spawn(a,g,x,pieces[p]))continue
      used[p]++
      for(let y=-1;y<=(must?0:left?a.length:-1);y++)
      for(const f of y<0?holes[x][p]:forms[pieces[p]]){
        if(must&&y===0&&(a[0]^f.rows[0])!==1023)continue
        const b=place(a,g,x,f,y)
        if(!b)continue
        stats.edges++
        const digs=d+Number(y===-1)
        const plus=digs>=6&&digs>d
        const sub=walk(b[0],b[1],i+1,digs,supplyMask)
        if(!(plus&&(supplyMask&~out[digs-6]))&&!sub.some((m,k)=>m&~out[k]))continue
        let valid=supplyMask
        if(!open(a,g,f,y)){
          stats.checks++
          const n=query(a,g,x,f,y)
          if(n>40)continue
          if(n===40)valid&=current[i][p]
        }
        if(plus)out[digs-6]|=valid
        for(let k=0;k<4;k++)out[k]|=sub[k]&valid
      }
      used[p]--
      if(out[3]===words)break
    }
    return out
  }
  function boundary(a,g,d,held){
    stats.roots++
    used.fill(0)
    used[types.indexOf(held)]=-1
    return walk(a,g,0,d,all)
  }
  return {boundary,stats}
}

export function run(pos,filter=null){
  const {query,stats:motion}=solver()
  const {boundary,stats:late}=language(pos,{query,filter})
  const result=graph(pos,'keys',query,boundary,filter)
  return {...result,late,motion}
}

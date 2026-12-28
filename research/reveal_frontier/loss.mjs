// The baseline at each node is its physical union. Only positive
// shortfalls need to travel up the public decision tree.
import assert from 'node:assert/strict'
import {count} from '../one_more_dig/matrix.mjs'

function lengths(W){
  const span=[]
  for(let t=0;t<=W[0].length;t++){
    const pre=W[0].slice(0,t)
    span.push(W.filter(w=>w.startsWith(pre)).length)
  }
  return span
}
const empty=new Map()
function add(m,id,a,b){
  if(!(a||b))return
  const v=m.get(id)
  if(v){v[0]+=a;v[1]+=b}
  else m.set(id,[a,b])
}
const col=[...'0123456789'].map(Number)
export function reduce({tree,W,unit},mode='legal',log=null){
  const span=lengths(W),base=unit+1,output={}
  const stats={decisions:0,full:0,junctions:0,losses:0,blocks:0,options:0}
  // Hide a signal only until the last OLD dig. Thereafter both
  // columns are always public. Early controls still fix the first move.
  function backup(node,path){
    if(!node.children)return empty
    const t=node.t
    const step=mode==='letters'?1:span[t]||1
    const seen=mode==='early'?2:mode==='late'?0:mode==='first'?Math.min(node.seen,1):node.seen
    if(step===1&&seen===2){
      stats.full++
      return empty
    }
    stats.decisions++
    const stride=step*100
    const idOf=index=>index-index%stride+(seen===0?0:seen===1?index%100-index%10:index%100)
    const many=node.children.length>1
    if(many)stats.junctions++
    const losses=[]
    for(const child of node.children){
      const cost=new Map()
      const sub=backup(child,log?[...path,child.move]:null)
      for(const [ix,[a,b]]of sub)add(cost,idOf(ix),a,b)
      if(!many)return cost
      // An action cannot recover points absent from its physical union.
      for(let i=0;i<node.mask.length;i++){
        const diff=node.mask[i]&~child.mask[i]
        if(!diff)continue
        const bonus=(diff&1024)?base:0
        const row=10*i
        if(seen===2){
          const id=idOf(row)
          for(const s of col)if(s!==i%10){
            const v=diff>>s&1
            if(v||bonus)add(cost,id+s,bonus+v,v)
          }
        }else{
          const v=count[diff&1023]
          add(cost,idOf(row),bonus*9+v,v)
        }
      }
      if(!cost.size&&!log)return empty
      losses.push(cost)
    }
    // A missing entry represents a zero-cost option. Take the
    // intersection of positive supports and the two separate minima.
    const smallest=losses.reduce((a,b)=>a.size<b.size?a:b)
    const best=new Map()
    for(const [id,[x,y]]of smallest){
      let a=x,b=y
      for(const v of losses){
        const p=v.get(id)
        if(!p){a=b=0;break}
        a=Math.min(a,p[0]);b=Math.min(b,p[1])
      }
      if(a||b)add(best,id,a,b)
    }
    if(best.size){
      stats.losses++
      stats.blocks+=best.size
    }
    if(log)log.push({path,t,step,seen,children:node.children.map(c=>c.move),
       cost:losses.map(v=>[...v]),best:[...best]})
    return best
  }
  for(const node of tree?.children||[]){
    const costs=backup(node,log?[node.move]:null)
    let upper=0,firstUpper=0,lost=0,freeLoss=0
    for(const x of node.mask)if(x){
      firstUpper+=9
      upper+=count[x&1023]
    }
    for(const [a,b]of costs.values()){lost+=a;freeLoss+=b}
    const total=firstUpper*base+upper-lost
    const first=Math.floor(total/base),keep=total%base,free=upper-freeLoss
    assert(0<first&&first<=firstUpper&&keep<=first&&keep<=free&&free<=upper)
    output[node.move]={first,keep,free,firstUpper,upper}
    stats.options++
  }
  return {output,stats}
}

import assert from 'node:assert/strict'
import {words} from '../horizon_reversal/solve.mjs'
import {hex,minimal} from './reduce.mjs'

function set(map,m,w){
  if(!map.has(m)||map.get(m).length>w.length)map.set(m,w)
}

// Independent, explicit lifting of small test demands. Optimize the number
// of nonzero requirements for each distinct exact support at the root.
export function challenges(data,v,u){
  const {tree}=data
  const all=words(v.mask,6)
  const origins=tree[0][0].actions
  const witness=(t,head)=>{
    const layer=tree[t]
    if(t===5){
      const j=all.indexOf(head)
      const masks=new Map()
      set(masks,(1n<<BigInt(layer.length))-1n,[])
      for(let d=6;d<=9;d++){
        let m=0n
        layer.forEach((s,i)=>{if(s.values[d-6]>>BigInt(j)&1n)m|=1n<<BigInt(i)})
        set(masks,m,[[head,d]])
      }
      return masks
    }
    const children=new Set(all.filter(w=>w.startsWith(head)).map(w=>w[t+1]))
    let joint=new Map([[-1n,[]]])
    for(const c of children){
      const table=witness(t+1,head+c),acc=new Map()
      for(const [a,l]of joint)for(const [b,r]of table)set(acc,a&b,l.concat(r))
      joint=acc
    }
    if(!t)return joint
    const parent=new Map()
    for(const [mask,demands]of joint){
      let m=0n
      for(const [i,node]of layer.entries())if(node.actions.some(a=>mask>>BigInt(a.to)&1n))
        m|=1n<<BigInt(i)
      set(parent,m,demands)
    }
    return parent
  }
  const table=witness(0,u)
  const minimalSets=minimal([...table.keys()])
  return minimalSets.map(m=>{
    const demands=table.get(m)
    assert(demands.length)
    const keys=origins.filter(a=>m>>BigInt(a.to)&1n).map(a=>a.key)
    return {mask:hex(m),keys,demands}
  })
}

import assert from 'node:assert/strict'
import {pop} from '../horizon_reversal/solve.mjs'
const bit=i=>1n<<BigInt(i)
const has=(m,i)=>!!(m&bit(i))
export const hex=m=>m.toString(16)

export function minimal(masks){
  const out=[]
  const ordered=[...new Set(masks)].filter(Boolean).sort((a,b)=>pop(a)-pop(b))
  for(const v of ordered)if(out.every(m=>(m&v)!==m))out.push(v)
  return out
}
// Exact minimum cardinality on a finite family. Only branch over the
// members of an uncovered set. Equal solutions use the smaller bit mask.
export function cover(masks){
  const seen=new Set()
  let best=0n,size=Infinity
  function visit(used,n){
    if(seen.has(used)||n>size)return
    seen.add(used)
    let m=masks.find(v=>!(v&used))
    if(!m){
      if(n<size||used<best){best=used;size=n}
      return
    }
    if(n===size)return
    while(m){
      visit(used|(m&-m),n+1)
      m&=m-1n
    }
  }
  visit(0n,0)
  return best
}
function classify(ids){
  const map=new Map()
  return ids.map(k=>{
    if(!map.has(k))map.set(k,map.size)
    return map.get(k)
  })
}
// Equal columns are interchangeable for the value of this task.
// They need not have the same optimal landing or the same buttons.
function partition(n,family){
  const rows=[...family]
  const cols=Array(n).fill(0n)
  for(let j=0;j<rows.length;j++){
    const flag=bit(j),r=rows[j]
    for(let i=0;i<n;i++)if(has(r,i))cols[i]|=flag
  }
  return classify(cols)
}
export function reduce(data,{basis}){
  const {tree}=data
  const classes=[[0]]
  for(let t=1;t<5;t++)classes.push(partition(tree[t].length,basis[t-1]))
  classes.push(classify(tree[5].map(r=>r.values.join('/'))))
  const reduced=[],selected=[]
  for(let t=0;t<5;t++){
    const choices=[],picks=[]
    const families=[...basis[t]]
    for(const {actions}of tree[t]){
      const bits=actions.map(a=>bit(a.to))
      const mask=bits.reduce((a,b)=>a|b,0n)
      const constraints=minimal(families.map(m=>m&mask))
      const keep=cover(constraints)
      assert(keep&&constraints.every(m=>m&keep))
      const edges=[]
      for(let i=0;i<actions.length;i++)if(keep&bits[i]){
        const to=classes[t+1][actions[i].to]
        if(!edges.some(e=>e.to===to))edges.push({key:actions[i].key,to})
      }
      picks.push(edges)
    }
    // A representative with few edges suffices to evaluate a class.
    for(const [i,edges]of picks.entries()){
      const id=classes[t][i]
      if(!choices[id]||edges.length<choices[id].actions.length)
        choices[id]={actions:edges,original:i}
    }
    reduced.push(choices)
    selected.push(picks)
  }
  const last=[]
  for(const [i,a]of tree[5].entries())last[classes[5][i]]=a
  reduced.push(last)
  return {reduced,selected,classes}
}

// Masks for first actions that solve a single test word at a given
// threshold, ignoring the constraints on simultaneous coverage.
export function single(r,u,actions){
  const found=new Set()
  for(const s of r.rows){
    const masks=actions.map(({key,to})=>[BigInt('0x'+(s.byU[u].actions[key]?.[2]||'0')),bit(to)])
    for(let i=0;i<s.perU;i++){
      let v=0n
      const b=bit(i)
      for(const [m,flag]of masks)if(b&m)v|=flag
      if(v)found.add(v)
    }
  }
  return found
}
export function first(data,c,r){
  const actions=data.tree[0][0].actions
  const keys=Array(data.tree[1].length)
  for(const a of actions)(keys[a.to]??=[]).push(a.key)
  const info={}
  for(const [j,u]of Object.keys(r.rows[0].byU).entries()){
    const individual=single(r,u,actions)
    let live=0n
    for(const m of individual)live|=m
    if(!live)continue
    const separate=minimal(individual),joint=minimal([...c.root[j]].map(m=>m&live))
    for(const v of individual)assert([...c.root[j]].some(m=>(m&live)===v))
    const pairs=[0,0,0,0]
    for(let a=0;a<keys.length;a++)for(let b=0;b<keys.length;b++){
      if(a===b||!has(live,a)||!has(live,b))continue
      if([...individual].some(m=>has(m,b)&&!has(m,a)))continue
      pairs[0]++
      const equal=![...individual].some(m=>has(m,a)&&!has(m,b))
      if(equal)pairs[1]++
      if([...c.root[j]].some(m=>has(m,b)&&!has(m,a)))pairs[equal?3:2]++
    }
    info[u]={live:hex(live),one:separate.map(hex),joint:joint.map(hex),
      fixed:hex(cover(separate)),safe:hex(cover(joint)),pairs,
      families:[individual.size,c.root[j].size]}
  }
  return {keys,info}
}

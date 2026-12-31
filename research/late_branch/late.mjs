// A query never takes a seed or an unrevealed item.
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {open} from '../first_split/engine.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {bound} from '../shortfall/quick.mjs'
import {matrix,lock} from '../exit_control/paths.mjs'
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const code=(f,y)=>types.indexOf(f.p)*4096+f.r*512+f.x*32+y+1
export const decode=i=>[i>>12,(i>>9)&3,(i>>5)&15,(i&31)-1]
function words(pool,k){
  if(!k)return ['']
  if(!pool)pool=types
  return [...pool].flatMap(p=>words(pool.replace(p,''),k-1).map(w=>p+w))
}
const tables=new Map()
export function supply(pool){
  if(tables.has(pool))return tables.get(pool)
  const bag=words(pool,3),bits=bag.map((_,i)=>1n<<BigInt(i))
  const full=(1n<<BigInt(bag.length))-1n
  const letter=Array.from({length:3},(_,i)=>Object.fromEntries([...types].map(p=>[p,bag.reduce((a,w,j)=>w[i]===p?a|bits[j]:a,0n)])))
  function make(states,t){
    const node={mask:states.reduce((a,[j])=>a|bits[j],0n),next:{}}
    if(t<3)for(const p of types){
      const subset=[]
      for(const [j,r]of states){
        const cur=bag[j][t]
        if(p===cur)subset.push([j,r])
        else if(p===r)subset.push([j,cur])
      }
      if(subset.length)node.next[p]=make(subset,t+1)
    }
    node.choices=Object.keys(node.next)
    return node
  }
  const roots=Object.fromEntries([...types].map(r=>[r,make(bag.map((_,j)=>[j,r]),0)]))
  const obs=Array.from({length:3},(_,i)=>[...new Set(bag.map(w=>w.slice(0,i)))].map(k=>
    bag.reduce((a,w,j)=>w.startsWith(k)?a|bits[j]:a,0n)))
  const z={roots,full,obs,bag,bits,letter}
  tables.set(pool,z)
  return z
}
export const pop=n=>n.toString(2).split('1').length-1

export function solve(o,gravity=false){
  assert(o.hold&&o.garbage_rows>=7)
  const {a:A,q,g:G,H,r:R,rem,pool}=matrix(o)
  const {roots,full,bag,letter}=supply(pool)
  const memo=new Map(),path=[]
  let nodes=0,checks=0,tests=0
  // Even for a geometric success, verify exact ordered kicks and both spawns.
  function certify(mask){
    for(let i=0;i<path.length;i++){
      const v=path[i]
      if(v.allowed===undefined){
        const {a,g,h,f,y}=v
        let m=full
        if(!gravity&&open(a,g,f,y)){v.allowed=full;continue}
        const id=[g,h,code(f,y),...a].join()
        let cost=memo.get(id)
        if(cost===undefined){
          checks++
          cost=distance(a,g,h,f,y,gravity)
          memo.set(id,cost)
        }
        if(!Number.isFinite(cost)||!spawn(a,g,h,f.p))m=0n
        else if(i<6){
          if(!spawn(a,g,h,q[i])||!gravity&&cost+Number(f.p!==q[i])>40)m=0n
        }else{
          if(!gravity&&cost===40)m&=letter[i-6][f.p]
          if(g+a.length>16)for(const p of types)if(!spawn(a,g,h,p))m&=~letter[i-6][p]
        }
        v.allowed=m
      }
      mask&=v.allowed
      if(!mask)break
    }
    return mask
  }
  // Keep coverage by three-lock prefix and time of fourth dig. Within an
  // identical six-lock prefix, any feasible suffix may be chosen per word.
  const groups=new Map(),stems=[0,0,0]
  let fixed=null,fastFixed=null,e=3
  let covers,leaf
  function hit(bits){
    if(!bits)return
    if(leaf&&leaf.mask===full)return
    tests++
    bits=certify(bits)
    if(!bits)return
    const moves=path.map(v=>code(v.f,v.y))
    if(!leaf){
      let s=0,d=0
      for(const v of path){s++;d+=Number(v.y===-1);if(d===4)break}
      assert(d===4&&s<=6)
      const key=moves.slice(0,3).join()
      if(!groups.has(key))groups.set(key,{steps:moves.slice(0,3),arrivals:[null,null,null]})
      const g=groups.get(key),j=s-4
      if(!g.arrivals[j])g.arrivals[j]={mask:0n,routes:[]}
      covers=g.arrivals[j]
      leaf={mask:0n,routes:[],j}
      e=Math.min(e,j)
      stems[j]++
    }
    if(bits&~covers.mask)covers.routes.push({bits:bits&~covers.mask,moves})
    covers.mask|=bits
    if(bits&~leaf.mask)leaf.routes.push({bits:bits&~leaf.mask,moves})
    leaf.mask|=bits
  }
  function visit(a,g,r,t,d,stock){
    nodes++
    if(t===6){leaf=null;stock=roots[r]}
    if(d===7){hit(stock.mask);return false}
    const h=H[d],spare=2+d-t
    if(bound({a,h:1<<h})>spare)return false
    const cur=q[t]
    const choices=t<6?(r===cur?[cur]:[cur,r]):stock.choices
    for(const p of choices){
      const next=t<6?null:stock.next[p]
      if(t>=6&&leaf&&!(next.mask&~leaf.mask))continue
      for(let y=-1;y<=(spare?a.length:-1);y++){
        if(y>0&&spare===1&&(a[0]>>h&1))break
        for(const f of y<0?digs[p][h]:forms[p]){
          if(y===0&&spare===1&&(a[0]>>h&1)&&(a[0]^f.rows[0])!==1023)continue
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          path.push({a,g,h,f,y})
          visit(b[0],b[1],p===cur?r:cur,t+1,d+Number(y<0),next)
          path.pop()
          if(t>=6&&leaf?.mask===full)break
        }
        if(t>=6&&leaf?.mask===full)break
      }
      if(t>=6&&leaf?.mask===full)break
    }
    if(t===6&&leaf){
      leaf.n=pop(leaf.mask)
      if(!fixed||fixed.n<leaf.n)fixed=leaf
      if(!fastFixed||fastFixed.j>leaf.j||fastFixed.j===leaf.j&&fastFixed.n<leaf.n)fastFixed=leaf
    }
  }
  visit(A,G,R,0,0,null)
  // Search earlier fourth-dig times even if they fail the final target.
  function earlier(a,g,r,t,d,k){
    if(d===4)return Boolean(certify(full))
    const h=H[d],cur=q[t],spare=k+d-t
    if(bound({a,h:1<<h})>spare)return false
    for(const p of r===cur?[cur]:[cur,r]){
      for(let y=-1;y<=(spare?a.length:-1);y++)for(const f of y<0?digs[p][h]:forms[p]){
        const b=lock(a,g,h,f,y,rem-d)
        if(!b)continue
        path.push({a,g,h,f,y})
        const ok=earlier(b[0],b[1],p===cur?r:cur,t+1,d+Number(y<0),k)
        path.pop()
        if(ok)return true
      }
    }
    return false
  }
  if(fixed)for(let j=0;j<e;j++)if(earlier(A,G,R,0,0,j)){e=j;break}
  return {bag,pool,nodes,checks,tests,groups:[...groups.values()],stems,fixed,fastFixed,e}
}

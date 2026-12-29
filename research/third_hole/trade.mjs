// Post hoc. When must a policy be allowed to trade a second-hole
// success for a third-hole success? Keep both extreme points and
// every corner exposed by a positive linear objective.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {prepare} from '../physical_sharing/reverse.mjs'
import {compile} from '../reveal_frontier/compile.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {place} from '../first_split/engine.mjs'
import {words} from '../after_success/solve.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {evaluate} from './value.mjs'
const dir=process.argv[2]
const read=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const data=read('queries'),v=read('values'),out=[]
prepare()

function hull(points){
  if(points.length===1)return points
  points.sort(([x,y],[s,t])=>s-x||t-y)
  const h=[]
  for(const [x,y]of points){
    if(h.length&&h.at(-1)[1]>=y)continue
    while(h.length>=2){
      const [s,t]=h.at(-2),[p,q]=h.at(-1)
      if((s-p)*(y-q)<(p-x)*(q-t))break
      h.pop()
    }
    h.push([x,y])
  }
  return h
}
function add(a,b){
  const points=[]
  for(const [x,y]of a)for(const [s,t]of b)points.push([x+s,y+t])
  return hull(points)
}
function solve(o,z){
  const trace=[],root={children:new Map()}
  const W=words({...o,g:o.g+1})
  const result=evaluate(o,compile(o),{trace})
  assert.deepEqual(result.output,z.output)
  for(const {path,words:rows}of trace){
    let n=root
    for(const k of path){
      if(!n.children.has(k))n.children.set(k,{children:new Map()})
      n=n.children.get(k)
    }
    assert(!n.leaf)
    n.leaf=rows
  }
  const depth=o.g+1,joint=z.top.filter(k=>z.tied.includes(k)),second={}
  function visit(node,t,d,a,g,parent,opening){
    const totals=new Map()
    function accumulate(id,h,c){
      const k=parent(id)
      if(totals.has(k)){
        const r=totals.get(k)
        r.h=add(r.h,h)
        for(let j=0;j<=depth;j++)r.c[j]+=c[j]
      }else totals.set(k,{h,c})
    }
    if(node.leaf){
      assert(!node.children.size)
      const aggregated=new Map()
      function accept(id,s,w){
        const k=parent(id)
        if(!aggregated.has(k))aggregated.set(k,{id,s:0,w:0})
        const e=aggregated.get(k)
        e.s+=s
        e.w+=w
      }
      for(const [j,m]of node.leaf){
        const i=Math.floor(j/100),stem=W[i]+String(j%100).padStart(2,'0')
        if(parent.full){
          for(let h=0;h<10;h++)if(h!==j%10)accept(stem+h,1,m>>h&1)
        }else accept(stem,9,count[m])
      }
      for(const {id,s,w}of aggregated.values())accumulate(id,[[s,w]],Array(depth+1).fill(w))
      return totals
    }
    const seen=Math.min(3,g+d-o.g),k=o.g-2
    const label=id=>id.slice(0,Math.min(k,t))+'/'+id.slice(k,k+seen)
    label.full=seen===3
    const choices=new Map()
    for(const [key,child]of node.children){
      const [i,r,x,y]=key.split('@').at(-1).split('/').map(Number)
      const f=forms[types[i]].find(f=>f.r===r&&f.x===x)
      const b=place(a,g,+o.h[d],f,y)
      for(const [id,r]of visit(child,t+1,d+(y<0),...b,label,opening??key)){
        if(t===1&&joint.includes(opening)){
          const actions=second[opening]??={}
          actions[key]=(actions[key]??0)+r.c[0]
        }
        if(!choices.has(id))choices.set(id,[])
        choices.get(id).push(r)
      }
    }
    for(const [id,opts]of choices){
      const h=hull(opts.flatMap(x=>x.h))
      const best=opts.filter(x=>x.h[0][0]===h[0][0])
      const c=Array.from({length:depth+1},(_,j)=>Math.max(...(j<=t?opts:best).map(x=>x.c[j])))
      assert.equal(h.at(-1)[1],c[0])
      assert.equal(h[0][1],c.at(-1))
      // Parent labels use only a prefix of each component.
      const [letters,holes]=id.split('/')
      accumulate(letters.padEnd(k,'?')+holes,h,c)
    }
    return totals
  }
  const {h,c}=visit(root,0,0,o.a,o.g,()=>0).get(0)
  assert.equal(h[0][0],z.short)
  assert.equal(c[0],z.best)
  assert.equal(c.at(-1),Math.max(...z.tied.map(k=>z.output[k].keep)))
  assert(c.every((x,i)=>!i||x<=c[i-1]))
  const first=c.findIndex(x=>x<c[0])
  assert(first>0)
  assert.equal(first===1,z.flip)
  const row={i:z.i,t:z.t,g:o.g,unit:z.unit,hull:h,constrained:c,first}
  if(first===2){
    assert.equal(joint.length,1)
    const [move]=joint
    assert(move.endsWith('/-1'))
    const fixed=second[move]
    const value=Math.max(...Object.values(fixed))
    assert(value<=z.best)
    row.commit={move,fixed,value}
  }
  return row
}
for(const z of v)if(z.priorCost){
  const {o}=data.find(p=>p.i===z.i&&p.t===z.t)
  out.push(solve(o,z))
}
writeFileSync(dir+'/trade.json',JSON.stringify(out,null,1)+'\n')
console.log('tradeoffs',out.length)

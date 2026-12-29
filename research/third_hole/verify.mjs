// Audit the extension without the packed tail or packed Bellman solver.
// Given the verified old-dig prefixes from #314, reach R and S explicitly
// by supported placements and forward BFS, then try every third column.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {distance,place,spawn} from '../first_split/engine.mjs'
import {compile} from '../reveal_frontier/compile.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'

// Optional tradeoff audit. Test each corner on an interior price and
// each edge at the proposed breakpoint. Also check all lock budgets.
function prices(h){
  const list=[[1,0]]
  for(let i=1;i<h.length;i++){
    const [s,t]=h[i-1],[p,q]=h[i]
    assert(s>p&&q>t)
    list.push([q-t,s-p])
  }
  list.push([0,1])
  const tests=[]
  for(let i=1;i<list.length;i++){
    const [a,b]=list[i-1],[c,d]=list[i]
    assert(a*d>b*c)
    tests.push([a+c,b+d],[c,d])
  }
  return tests
}
function check(o,rep,trade,signals){
  const test=trade?prices(trade.hull):[]
  const size=trade?o.g+2:0
  const zeros=trade?[0,1].map(v=>Array(size).fill(v).concat(test.map(([a,b])=>a+b*v))):null
  function better(prev,z,t){
    if(!prev)return z
    if(trade){
      const before=Math.floor(prev.k/B),after=Math.floor(z.k/B)
      for(let i=0;i<prev.extra.length;i++){
        if(i<size&&t<i&&before!==after){
          if(after>before)prev.extra[i]=z.extra[i]
        }else prev.extra[i]=Math.max(prev.extra[i],z.extra[i])
      }
    }
    prev.k=Math.max(prev.k,z.k)
    prev.v=Math.max(prev.v,z.v)
    return prev
  }
  const holes=[...o.h].map(Number)
  const cols=[0,1,2,3,4,5,6,7,8,9]
  function pool(w){
    let p=o.last
    for(const x of w)p=p.replace(x,'')||types
    return p
  }
  const extra=pool(rep.W[0]).length
  const unit=rep.unit*9*extra,B=unit+1
  const memo=new Map(),end=new Map(),done=new Map()
  function ok(a,g,h,f,y,use){
    const key=[g,h,f.p,f.r,f.x,y,...a].join('.')
    if(!memo.has(key))memo.set(key,distance(a,g,h,f,y,false))
    return memo.get(key)+use<=40
  }
  function choices(a,g,h,u,q,spare,accept){
    if(!spawn(a,g,h,q[0]))return false
    for(const p of new Set([q[0],u])){
      if(!spawn(a,g,h,p))continue
      for(const f of forms[p])for(let y=-1;y<=(spare?a.length:-1);y++){
        if(y<0&&f.rows[0]!==1<<h)continue
        const next=place(a,g,h,f,y)
        if(!next)continue
        if(accept(...next,p===q[0]?u:q[0],q.slice(1),y<0,()=>ok(a,g,h,f,y,Number(p!==q[0]))))return true
      }
    }
    return false
  }
  // Cache all endpoints after S, keeping the spare preparation if any.
  function exits(a,g,u,q,r,s){
    const key=[g,u,q,r,s,...a].join('/')
    if(end.has(key))return end.get(key)
    const paths=[]
    function search(a,g,u,q,d){
      if(d===2){
        paths.push({a,g,u,q})
        return
      }
      const h=d===0?r:s
      choices(a,g,h,u,q,q.length>2-d,(b,m,v,w,dig,legal)=>{
        if(legal())search(b,m,v,w,d+dig)
      })
    }
    search(a,g,u,q,0)
    assert(paths.length>0)
    end.set(key,paths)
    return paths
  }
  function one(a,g,u,q,h){
    return choices(a,g,h,u,q,q.length>1,(b,m,v,w,dig,legal)=>
      (dig||one(b,m,v,w,h))&&legal())
  }
  function third(z,x){
    const {a,g,u}=z,q=z.q+x
    const key=[g,u,q,...a].join('/')
    if(done.has(key))return done.get(key)
    const ans=cols.map(h=>one(a,g,u,q,h))
    done.set(key,ans)
    return ans
  }
  function label(n,id){
    return id.slice(0,Math.min(n.t,o.g-2))+'/'+id.slice(o.g-2,o.g-2+n.seen)
  }
  const fixed={},cells={}
  function solve(n,a,g,u,d,parent){
    const result=new Map()
    function add(id,k,v,extra){
      const key=label(parent,id),row=result.get(key)
      if(!row)result.set(key,{id,k,v,extra:trade?extra.slice():null})
      else{
        row.k+=k
        row.v+=v
        if(trade)for(let j=0;j<extra.length;j++)row.extra[j]+=extra[j]
      }
    }
    if(!n.children){
      assert(d===o.g&&g>=3&&n.t>=o.g)
      for(const [j,m]of n.mask.entries())if(m&1023){
        const r=j%10,w=rep.W[Math.floor(j/10)]
        for(const s of cols)if(m>>s&1){
          const paths=exits(a,g,u,(o.ready+w).slice(n.t),r,s)
          for(const x of pool(w)){
            const possible=paths.map(z=>third(z,x))
            for(const t of cols)if(s!==t){
              const v=Number(possible.some(row=>row[t]))
              add(w+x+r+s+t,B+v,v,zeros?.[v])
            }
          }
        }
      }
    }else{
      const best=new Map()
      for(const c of n.children)if(c.mask.some(m=>m&1023)){
        for(const [key,z]of descend(c,a,g,u,d,n)){
          if(n.t===1&&trade?.commit?.move===n.move)fixed[c.move]=(fixed[c.move]??0)+z.v
          if(signals&&n.t===1&&signals.move===n.move){
            assert(/^[IOTSZJL]\/\d$/.test(key))
            ;(cells[key[0]+key[2]]??={})[c.move]=z.v
          }
          best.set(key,better(best.get(key),z,n.t))
        }
      }
      for(const {id,k,v,extra}of best.values())add(id,k,v,extra)
    }
    return result
  }
  function descend(c,a,g,u,d,parent){
    const parts=c.move.split('@')
    const cur=parts.length===2?parts[0]:o.ready[c.t-1]
    const [i,r,x,y]=parts.at(-1).split('/').map(Number),p=types[i]
    const f=forms[p].find(z=>z.r===r&&z.x===x)
    assert(p===cur||p===u)
    assert(ok(a,g,holes[d],f,y,Number(p!==cur)))
    const b=place(a,g,holes[d],f,y)
    return solve({...c,seen:Math.min(3,b[1]+d+(y<0)-o.g)},...b,p===cur?u:cur,d+(y<0),parent)
  }
  const output={}
  let opt
  for(const n of rep.tree.children)if(n.mask.some(m=>m&1023)){
    const row=descend(n,o.a,o.g,o.held,0,rep.tree).get('/')
    const {k,v}=row
    if(trade)opt=better(opt,row,0)
    output[n.move]={prior:Math.floor(k/B),keep:k%B,free:v}
  }
  if(trade){
    if(trade.commit)assert.deepEqual(fixed,trade.commit.fixed)
    if(signals){
      for(const [k,m]of Object.entries(signals.cells))assert.deepEqual(m,cells[k]??{})
      for(const k of Object.keys(cells))assert(signals.cells[k])
    }
    assert.deepEqual(opt.extra.slice(0,size),trade.constrained)
    for(const [i,[a,b]]of test.entries()){
      const [s,t]=trade.hull[i>>1]
      assert(Number.isSafeInteger(s*a+t*b))
      assert.equal(opt.extra[size+i],s*a+t*b)
    }
  }
  return {unit,output}
}
const [queries,dir,dest,mode]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(f)).toString().trim().split('\n').filter(Boolean).map(JSON.parse)
const data=read(queries+'/queries.gz'),values=read(dir+'/values.gz')
const tests=mode?JSON.parse(readFileSync(dir+'/signals.json')):[]
const trades=mode?JSON.parse(readFileSync(dir+'/trade.json')):[]
if(mode)assert.equal(trades.length,values.filter(z=>z.priorCost).length)
prepare()
let n=0,actions=0
for(const z of values){
  if(mode&&!z.priorCost)continue
  const trade=trades.find(v=>v.i===z.i&&v.t===z.t)
  if(mode)assert(trade)
  const {o}=data.find(c=>c.i===z.i&&c.t===z.t)
  const rep=compile(o,new Set(Object.keys(z.output)))
  const ref=check(o,rep,trade,tests.find(v=>v.i===z.i&&v.t===z.t))
  assert.deepEqual(ref,{unit:z.unit,output:z.output},JSON.stringify([z.i,z.t]))
  actions+=Object.keys(ref.output).length
  n++
  if(n%25===0)console.log(n,actions)
}
console.log('verified',n,actions)
writeFileSync(dest+(mode?'/trade-check.json':'/checked.json'),JSON.stringify({positions:n,actions})+'\n')

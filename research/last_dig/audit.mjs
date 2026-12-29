// Check all achievable second-hole endpoints and each of their
// final-letter/column bitmaps. Forward suffix code adapted from #321.
// Text observation histories implement the four public optimizations.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {distance,place,spawn} from '../first_split/engine.mjs'
import {compile} from '../reveal_frontier/compile.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {observation} from '../exit_map/price.mjs'
import {signals} from './signals.mjs'
import {compile as cut} from './cut.mjs'

function check(o,rounded=false){
  const p=h=>+h===0||+h===9?1:2
  function mass(r,s,t){
    if(!rounded)return 1
    return 272**2*p(r)*p(s)*p(t)/((18-p(r))*(18-p(s)))
  }
  const rep=compile(o),tree=cut(o)
  const stats={routes:0,groups:0,paths:0,cells:0,distinct:0}
  const holes=[...o.h].map(Number)
  const cols=[0,1,2,3,4,5,6,7,8,9]
  function pool(w){
    let p=o.last
    for(const x of w)p=p.replace(x,'')||types
    return p
  }
  const extra=pool(rep.W[0]).length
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

  // Match by exact history, so two routes into the same state are
  // still checked separately. Old nodes missing from #314 cannot win S.
  function link(n,old,a,g,u,d){
    n.old=old
    if(!n.children){
      assert.deepEqual([n.a,n.g,n.u,n.d],[a,g,u,o.g])
      return
    }
    if(old)old.shown=Math.min(3,g+d-o.g)
    for(const c of n.children){
      const parts=c.move.split('@')
      const cur=parts.length===2?parts[0]:o.ready[c.t-1]
      const [i,r,x,y]=parts.at(-1).split('/').map(Number),p=types[i]
      const f=forms[p].find(z=>z.r===r&&z.x===x)
      if(old?.children?.find(v=>v.move===c.move)?.mask.some(m=>m&1023))
        assert(ok(a,g,holes[d],f,y,Number(p!==cur)))
      link(c,old?.children?.find(v=>v.move===c.move),...place(a,g,holes[d],f,y),p===cur?u:cur,d+(y<0))
    }
  }
  if(tree.tree)link(tree.tree,rep.tree,o.a,o.g,o.held,0)
  const modes=[0,1,2,3]
  const local=new Map()
  const idOf=(a,g,u,c)=>[g,u,c,...a].join(',')
  function inspect(n,j,k,a,u,c,masks){
    const id=100*j+k
    if(!local.has(id))local.set(id,[])
    local.get(id).push([idOf(a.a,a.g,types[u],types[c]??''),...masks].join('/'))
  }
  // Score a continuation with an independently chosen endpoint for
  // each allowed observation at the cut. Use explicit world strings.
  function leaf(n,union){
    const old=n.old
    if(!old){assert.equal(local.size,0);assert.equal(union.size,0);return}
    old.rows=[]
    const {a,g,u,t}=n
    const before=stats.groups
    for(const [j,m]of old.mask.entries())if(m&1023){
      const r=j%10,i=Math.floor(j/10),w=rep.W[i]
      for(const s of cols)if(m>>s&1){
        const paths=exits(a,g,u,(o.ready+w).slice(t),r,s)
        const values=[],by=modes.map(()=>new Map())
        const letters=[...pool(w)]
        for(const z of paths){
          const row=letters.map(x=>third(z,x))
          const masks=row.map(hs=>hs.reduce((v,b,h)=>v|((h!==s&&b)?1<<h:0),0))
          values.push([idOf(z.a,z.g,z.u,z.q),...masks].join('/'))
          const scores=modes.map(()=>new Map())
          for(const [l,x]of letters.entries())for(const h of cols)if(h!==s&&row[l][h]){
            const labels=['',x,String(h),x+h]
            for(const k of modes){
              const map=scores[k],key=labels[k]
              map.set(key,mass(r,s,h)+(map.get(key)||0))
            }
          }
          for(const k of modes)for(const [key,v]of scores[k])if(v>(by[k].get(key)||0))by[k].set(key,v)
        }
        const id=i*100+r*10+s
        assert.deepEqual(local.get(id)?.sort(),values.sort())
        local.delete(id)
        stats.groups++
        stats.paths+=paths.length
        stats.distinct+=new Set(values).size
        stats.cells+=paths.length*9*extra
        for(const [l,x]of letters.entries()){
          let mask=0
          for(const h of cols)if(by[3].has(x+h))mask|=1<<h
          assert.equal(union.get(100*(i*extra+l)+r*10+s),mask)
        }
        old.rows.push({w,r,s,by})
      }
    }
    assert.equal(local.size,0)
    assert.equal(union.size,(stats.groups-before)*extra)
    if(old.rows.length)stats.routes++
  }
  const {v,arms,scores}=signals(o,tree,{inspect,leaf})
  function backup(n,mode,parent){
    const m=new Map()
    const len=o.g-3+(mode&1)
    const holes=mode&2?3:2
    function label(node,w,h){
      return w.slice(0,Math.min(node.t,len))+'/'+h.slice(0,Math.min(node.shown,holes))
    }
    function sum(w,h,b){
      const id=label(parent,w,h)
      m.set(id,(m.get(id)||0)+b)
    }
    if(!n.children){
      for(const {w,r,s,by}of n.rows)for(const [id,b]of by[mode]){
        const x=mode&1?id[0]:'',h=mode&2?id.at(-1):''
        sum(w+x,''+r+s+h,b)
      }
      return m
    }
    const best=new Map()
    for(const c of n.children)if(c.mask.some(v=>v&1023)){
      for(const [id,b]of backup(c,mode,n))if(b>(best.get(id)||0))best.set(id,b)
    }
    for(const [id,b]of best)sum(...id.split('/'),b)
    return m
  }
  const other={}
  if(rep.tree)for(const c of rep.tree.children)if(c.mask.some(v=>v&1023)){
    other[c.move]=modes.map(k=>backup(c,k,rep.tree).get('/')||0)
  }
  if(rounded)return other
  assert.deepEqual(arms,other)
  assert.equal(stats.paths,v.stats.visits??0)
  return {stats,arms,scores}
}
const [source,dest,low,high]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(source+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
prepare()
if(source==='bridge'){
  const {o}=JSON.parse(readFileSync(dest+'/bridge.json'))
  writeFileSync(dest+'/cross.json',JSON.stringify(check(o))+'\n')
}else if(source==='rounded'){
  const readJSON=file=>JSON.parse(readFileSync(dest+'/'+file+'.json')).rows
  const a=readJSON('delay'),b=readJSON('rounded')
  const queries=gunzipSync(readFileSync(dest+'/values.gz')).toString().trim().split('\n').map(JSON.parse)
  const opt=z=>Object.keys(z.moves).filter(k=>z.moves[k].at(-1)===z.values.at(-1)).sort()
  const changes=[]
  assert.equal(a.length,b.length)
  for(const [j,z]of b.entries()){
    const {i,t}=z
    assert.deepEqual([i,t],[a[j].i,a[j].t])
    const before=opt(a[j]),after=opt(z)
    if(JSON.stringify(before)===JSON.stringify(after))continue
    const {o,wide,arms,unit}=queries.find(v=>v.i===i&&v.t===t)
    const scores=check(o,true)
    for(const [k,v]of Object.entries(scores)){
      assert.equal(v[0],z.moves[k][0])
      assert.equal(v[3],z.moves[k].at(-1))
    }
    assert.deepEqual(Object.keys(scores).sort(),Object.keys(z.moves).sort())
    changes.push({i,t,o,wide,unit,arms,before,after,mass:z.unit,scores,disjoint:!after.some(k=>before.includes(k))})
  }
  console.log('reweighted',a.length,changes.length,changes.filter(x=>x.disjoint).length)
  writeFileSync(dest+'/changes.json',JSON.stringify(changes,null,1)+'\n')
}else runPanel()
function runPanel(){
const n=JSON.parse(readFileSync(source+'/draw.json')).seeds.length
for(let i=+(low||0);i<+(high||n);i++){
  const data=[]
  for(const {observation:raw,decision}of read(String(i).padStart(2,'0')+'.jsonl').slice(0,-1)){
    const o=observation(raw)
    if(!o||!decision.inputs)continue
    data.push({i,t:raw.locked,...check(o)})
  }
  writeFileSync(dest+'/'+i+'.gz',gzipSync(data.map(x=>JSON.stringify(x)+'\n').join('')))
  if((i+1)%8===0)console.log(i+1)
}
}

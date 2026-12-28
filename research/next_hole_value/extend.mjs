// Every ordered seven-draw continuation has a single index. Propagate
// the surviving words through physical placements, independently of
// when a legal policy will be allowed to distinguish the outcomes.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {types,forms} from '../last_source/solver.mjs'
import {solver} from '../physical_sharing/reverse.mjs'
import {spawn,place,open} from '../first_split/engine.mjs'

const root=new URL('evidence/',import.meta.url)
const rows=readFileSync('research/horizon_reversal/evidence/panels.jsonl','utf8').trim().split('\n').map(JSON.parse)
const graphs=gunzipSync(readFileSync('research/conditional_covers/evidence/graphs.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const pieces=[...types],digs=Array.from({length:10},(_,h)=>pieces.map(p=>forms[p].filter(f=>f.rows[0]===1<<h)))
const pop=Array.from({length:1024},(_,m)=>m.toString(2).replaceAll('0','').length)
const cache=new Map()
function supply(bag){
  if(cache.has(bag))return cache.get(bag)
  const all=(1n<<5040n)-1n
  const seen=pieces.map(()=>pieces.map(()=>[all,0n,0n,0n,0n,0n,0n,0n]))
  const current=pieces.map(()=>pieces.map(()=>0n))
  const have=new Int8Array(7)
  function build(pool,i,start,width){
    const n=width/pop[pool]
    let j=start
    for(let p=0;p<7;p++)if(pool>>p&1){
      const m=((1n<<BigInt(n))-1n)<<BigInt(j)
      have[p]++
      current[i][p]|=m
      for(let k=0;k<7;k++)for(let l=1;l<=have[k];l++)seen[i][k][l]|=m
      if(i<6)build((pool^(1<<p))||127,i+1,j,n)
      else assert.equal(n,1)
      have[p]--
      j+=n
    }
    assert.equal(j,start+width)
  }
  build(bag,0,0,5040)
  cache.set(bag,{seen,current,all})
  return cache.get(bag)
}
const stats={calls:0,old:0,extended:0,newPaths:0,byLength:[0,0,0,0,0,0,0]}
const output=[]
for(const [index,g] of graphs.entries()){
  if(!g.term.some(t=>t[3]!=='0'))continue
  const {query}=solver()
  const row=rows[index],H=[...row.h].map(Number)
  const {seen,current,all}=supply(row.mask)
  const used=new Int8Array(7),path=[]
  const ids=new Map()
  function intern(m){
    if(!ids.has(m))ids.set(m,ids.size)
    return ids.get(m)
  }
  const children={}
  let routes
  function visit(a,height,d,i,words,reveal,z,credit){
    stats.calls++
    const h=d===9?z:H[d],left=d-3-i
    assert(left>=0&&i<7&&((d===9)===(z!==null)))
    let need=0
    for(let j=0;a[j]>>h&1;j++){
      need+=10-pop[a[j]]
      if(need>4*left)return
    }
    const must=left===1&&(a[0]>>h&1)
    for(let p=0;p<7;p++)if(!spawn(a,height,h,pieces[p]))words&=~current[i][p]
    for(let p=0;p<7;p++){
      const incoming=words&seen[i][p][used[p]+1]
      if(!incoming||!spawn(a,height,h,pieces[p]))continue
      used[p]++
      for(let y=-1;y<=(must?0:left?a.length:-1);y++)
      for(const f of y<0?digs[h][p]:forms[pieces[p]]){
        if(must&&y===0&&(a[0]^f.rows[0])!==1023)continue
        const next=place(a,height,h,f,y)
        if(!next)continue
        let allowed=incoming
        if(!open(a,height,f,y)){
          const n=query(a,height,h,f,y)
          if(n>40)continue
          if(n===40)allowed&=current[i][p]
          if(!allowed)continue
        }
        const done=d+Number(y<0)
        path.push([p,f.r,f.x,y].join('/'))
        const r=reveal??(next[1]>9-done?i+1:null)
        if(done===10){
          stats.newPaths++
          credit(allowed)
        }else if(done===9&&d===8){
          assert(r!==null&&r<=i+1)
          stats.old++
          stats.byLength[i+1]++
          const extensions=[]
          for(let x=0;x<10;x++)if(x!==H[8]){
            let covered=0n
            visit(...next,done,i+1,allowed,r,x,m=>{
              // Only one continuation per word is needed after the
              // old deadline. All required letters and the hole are public.
              const extra=m&~covered
              if(extra)extensions.push([x,intern(extra),path.slice(i+1)])
              covered|=m
            })
          }
          routes.push([path.slice(),intern(allowed),r,extensions])
          if(extensions.length)stats.extended++
        }else visit(...next,done,i+1,allowed,r,z,credit)
        path.pop()
      }
      used[p]--
    }
  }
  for(const [id,state] of g.physical[5].entries()){
    if(g.term[id][3]==='0')continue
    const [height,t,d,held,bag,...a]=state.split('/')
    assert(+bag===row.mask&&+t===5)
    used.fill(0)
    used[types.indexOf(held)]=-1
    routes=[]
    visit(a.map(Number),+height,+d,0,all,+height>9-d?0:null,null,null)
    const m=[...ids.keys()]
    const got=routes.reduce((b,x)=>b|m[x[1]],0n)
    const width=5040n/BigInt(g.sizes.reduce((a,b)=>a*b,1))
    const block=(1n<<width)-1n
    let expanded=0n
    for(let bits=BigInt('0x'+g.term[id][3]),j=0n;bits;bits>>=1n,j+=width)
      if(bits&1n)expanded|=block<<j
    assert.equal(got,expanded)
    children[id]=routes
  }
  output.push({index,children,masks:[...ids.keys()].map(m=>m.toString(16))})
}
const raw=output.map(r=>JSON.stringify(r)+'\n').join('')
const file=new URL('paths.jsonl.gz',root)
if(process.argv.includes('--save'))writeFileSync(file,gzipSync(raw,{level:9}),{flag:'wx'})
else assert(gunzipSync(readFileSync(file)).toString()===raw)
console.log({inputs:output.length,bytes:raw.length,...stats})

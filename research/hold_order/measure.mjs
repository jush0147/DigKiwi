// Compare every reachable boundary and every (first placement, boundary).
import assert from 'node:assert/strict'
import {query,decode,group,supports} from './search.mjs'
import {normalize} from '../exit_control/paths.mjs'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {performance} from 'node:perf_hooks'
const fullMask=a=>a.reduce((v,r)=>v|r.mask,0)
function stem(a,need){
  const u=new Map()
  for(const v of a){
    const k=v.path.slice(0,6).join()
    const m=(u.get(k)||0)|v.mask
    if((m&need)===need)return true
    u.set(k,m)
  }
  return false
}
function analyze({hits,z,pool,nodes,checks},reduce,wide){
  const hash=createHash('sha256'),answers=[]
  let extra=0
  const rows=[hits,hits.filter(a=>a.clean)]
  for(const set of rows){
    const holds=[],fixed=[],exits=[],pairs=[],first=new Set(),byX=new Map()
    // A terminal allowed to depend on the first reveal. Combine only
    // second moves that agree throughout that particular X class.
    if(!reduce&&z.m===3){
      const before=performance.now()
      for(const [act,a]of group(set,v=>v.path[0])){
        const map=new Map()
        for(const b of group(a,v=>v.end).values()){
          for(const c of group(b,v=>v.path[1]).values()){
            const mask=fullMask(c)
            let x=0
            for(const row of z.obs[1])if((mask&row)===row)x|=row
            map.set(b[0].r,(map.get(b[0].r)||0)|x)
          }
        }
        byX.set(act,map)
      }
      extra+=performance.now()-before
    }
    let inside=0,outside=0,shared=0,outStem=0,inStem=0,oracle=0,rootWide=0
    for(const [h,a]of group(set,v=>v.r)){
      const need=reduce?z.first[h]:z.full
      if(supports(a,z,need)){
        holds.push(h)
        if(stem(a,need))fixed.push(h)
      }
    }
    for(const [e,a]of group(set,v=>v.end)){
      const h=e[0],need=reduce?z.first[h]:z.full
      if((fullMask(a)&need)!==need)continue
      oracle++
      if(!supports(a,z,need))continue
      exits.push(e)
      const s=stem(a,need)
      if(s)shared++
      if(pool.includes(h)){inside++;if(s)inStem++}
      else {outside++;if(s)outStem++}
      if(!reduce&&z.m===2&&pool.includes(h))assert(s)
      for(const [act,b]of group(a,v=>v.path[0]))if(supports(b,z,need)){
        pairs.push(e+'/'+act)
        first.add(act)
        if(decode(act).join('/')===wide)rootWide++
      }
    }
    const common=[...new Set(exits.map(k=>k[0]))].sort().join('')
    const info={common,holds:holds.sort().join(''),fixed:fixed.sort().join(''),inside,outside,
                shared,outStem,inStem,oracle,n:exits.length,pairs:pairs.length,first:first.size,rootWide}
    hash.update(JSON.stringify([info,exits.sort(),pairs.sort()]))
    if(!reduce&&z.m===3){
      const byHold=new Set(), maps=[...byX.values()]
      for(const m of maps)for(const [h,mask]of m)if(mask===z.full)byHold.add(h)
      info.x=+maps.some(m=>[...m.values()].reduce((a,b)=>a|b,0)===z.full)
      info.xHold=[...byHold].sort().join('')
      assert.deepEqual([...byHold].filter(h=>pool.includes(h)).sort(),[...common].filter(h=>pool.includes(h)))
      assert(!exits.length||info.x)
    }
    answers.push(info)
  }
  return {extra,answers,hash:hash.digest('hex'),paths:hits.length,checks,nodes}
}
function run(o,proposal,rev){
  const clock=[]
  let full,small,flex=[]
  for(const reduce of rev?[true,false]:[false,true]){
    const a=performance.now()
    const search=query(o,reduce)
    const ans=analyze(search,reduce,normalize(o,proposal))
    clock[Number(reduce)]=performance.now()-a-ans.extra
    delete ans.extra
    if(reduce)small=ans
    else{
      full=ans
      const {z,hits}=search
      for(const s of [hits,hits.filter(r=>r.clean)]){
        const actions=[...group(s,x=>x.path[0])].filter(([,v])=>supports(v,z)).map(([a])=>a)
        const fast=s.filter(r=>r.path.slice(0,6).filter(a=>(a&31)===0).length>=5)
        flex.push({any:+supports(s,z),six:+stem(s,z.full),fast:+supports(fast,z),
                   moves:actions.length,wide:+actions.some(a=>decode(a).join('/')===normalize(o,proposal))})
      }
    }
  }
  assert.deepEqual(full.answers.map(({x,xHold,...r})=>r),small.answers)
  assert.equal(full.hash,small.hash)
  const {answers,hash,...all}=full
  const {paths,checks,nodes}=small
  return {t:o.locked,m:7-o.locked%7,O:!o.next.slice(-(o.locked%7)).includes('O'),
          all,small:{paths,checks,nodes},hash,
          scores:answers.map((x,i)=>({...x,...flex[i]})),clock}
}
const data=readFileSync(0,'utf8').trim().split('\n').map(JSON.parse)
const end=data.pop()
const index=+process.argv[2]
assert(end.strategy==='wide'&&end.source==='reject'&&end.bound===null&&end.limit===240)
let j=0
for(const {observation:o,decision:d} of data){
  const m=7-o.locked%7
  if(!o.hold||m<2||m>4||o.garbage_rows<5+m||o.locked>240-7-m||d.action!=='play')continue
  const v=run(o,d,(index+j++)%2)
  console.log(JSON.stringify(v))
}

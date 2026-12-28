// Exchange follow-up to #305 and #314. Derive both families from
// exactly the same legal five-dig routes at a single public position.
import {readFileSync,writeFileSync} from 'node:fs'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import assert from 'node:assert/strict'

const file=new URL('dev/examples.json',import.meta.url)
const {six}=JSON.parse(readFileSync(file))
const o=six.public
const holes=[...o.h].map(Number).concat(six.r)
const cols=[0,1,2,3,4,5,6,7,8,9].filter(v=>v!==six.r)
const bits=m=>cols.filter(v=>m>>v&1)
const masks={throughOld:new Map(),untilVisible:new Map()}
let wins=0
function record(map,pre,s,path){
  const k=pre.join(' ')
  if(!map.has(k))map.set(k,{pre,mask:0,wins:{}})
  const v=map.get(k)
  v.mask|=1<<s
  v.wins[s]??=path
}

function go(a,g,d,u,s,path,early,late){
  if(d===5){
    assert(early&&late)
    record(masks.throughOld,late,s,path)
    record(masks.untilVisible,early,s,path)
    wins++
    return
  }
  if(d===4&&s===null){
    for(const v of cols)go(a,g,d,u,v,path,early,late)
    return
  }
  const t=path.length,h=holes[d]??s,c=o.ready[t]
  if(!spawn(a,g,h,c))return
  for(const p of new Set([c,u]))for(const f of forms[p]){
    if(!spawn(a,g,h,p))continue
    for(let y=-1;y<=(d===t?a.length:-1);y++){
      if(y===-1&&f.rows[0]!==1<<h)continue
      const b=place(a,g,h,f,y)
      if(!b||distance(a,g,h,f,y,false)+Number(p!==c)>40)continue
      const nd=d+(y===-1),next=[...path,[types.indexOf(p),f.r,f.x,y].join('/')]
      go(...b,nd,p===c?u:c,s,next,
         early??(nd+b[1]>=5?next:null),late??(nd===3?next:null))
    }
  }
}
go(o.a,3,0,o.held,null,[],null,null)
assert.equal(wins,six.proof.winning)

function result(map){
  const entries=[...map.values()]
  const masks=[...new Set(entries.map(v=>v.mask))]
  const maximal=masks.filter(m=>!masks.some(v=>m!==v&&!(m&~v))).sort((a,b)=>a-b)
  const can=m=>maximal.some(v=>!(m&~v))
  const minimal=[]
  let feasible=0
  for(let m=0;m<1024;m++)if(!(m>>six.r&1)){
    if(can(m))feasible++
    else if(bits(m).every(v=>can(m^(1<<v))))minimal.push(bits(m))
  }
  return {maximal,feasible,minimal,maximum:Math.max(...minimal.map(a=>a.length)),
          routes:maximal.map(m=>entries.find(v=>v.mask===m))}
}
const throughOld=result(masks.throughOld),untilVisible=result(masks.untilVisible)
assert.deepEqual(untilVisible.maximal,six.maximal)
assert.deepEqual([throughOld.maximum,untilVisible.maximum],[5,6])
for(const m of throughOld.maximal)assert(untilVisible.maximal.some(v=>!(m&~v)))
for(const {maximal,feasible,minimal,maximum}of [throughOld,untilVisible]){
  console.log(maximal,feasible,maximum,minimal.filter(s=>s.length===maximum))
}
writeFileSync(process.argv[2]+'/sharing.json',JSON.stringify({o,r:six.r,cols,wins,throughOld,untilVisible},null,1)+'\n')

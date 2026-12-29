// Post hoc geometry only. Three cumulative lower bounds on preparations.
// The last uses unavoidable vertical contact above singleton holes.
import {forms,types} from '../last_source/solver.mjs'
import {place} from '../first_split/engine.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'

const gap=Array.from({length:1024},(_,v)=>10-v.toString(2).split('1').length+1)
export function prices(a,h){
  const free=(x,r)=>{while(a[r]>>x&1)r++;return r}
  const lift=[]
  if(!h.length)return {value:[0,0,0],lift}
  let mandatory=0
  const used=new Set()
  const last=Array(10).fill(0)
  for(const target of h){
    mandatory=free(target,Math.max(mandatory,last[target]))
    last[target]=mandatory+1
    used.add(target)
    for(let x=0;x<10;x++){
      if(used.has(x)||last[x])continue
      const b=free(x,0)
      if(b<mandatory&&(!x||a[b]>>(x-1)&1)&&(x===9||a[b]>>(x+1)&1)){
        const v=free(x,b+1)
        lift.push([x,b,v])
        last[x]=v+1
      }
    }
  }
  const value=[0,1,2].map(mode=>{
    const after=Array(10).fill(0)
    if(mode===2)for(const [x,,v]of lift)after[x]=v+1
    let depth=0,missing=0,min=0
    for(const [j,x]of h.entries()){
      const r=free(x,Math.max(mode?depth:0,after[x]))
      after[x]=r+1
      while(depth<r)missing+=gap[a[depth++]||0]
      const outside=mode===2?lift.filter(([,b,v])=>b<depth&&v>=depth).length:0
      min=Math.max(min,Math.ceil((missing+outside-3*j)/4))
    }
    return min
  })
  assert(value[0]<=value[1]&&value[1]<=value[2])
  return {value,lift}
}
const make=()=>({n:0,forced:0,ordered_gain:0,contact_gain:0,above_pre:0,above_pre_new:0,
                 stars:0,new_stars:0,sum:[0,0,0]})
function record(group,z,d,c){
  const [repeated,ordered,contact]=z.value
  group.n++
  group.forced+=+(z.lift.length>0)
  group.ordered_gain+=+(ordered>repeated)
  group.contact_gain+=+(contact>ordered)
  group.above_pre+=+(contact+d>c[1])
  group.above_pre_new+=+(contact+d>Math.max(c[1],ordered+d))
  for(const cost of c.slice(2)){
    group.stars+=+(contact+d>cost)
    group.new_stars+=+(contact+d>Math.max(cost,ordered+d))
  }
  group.sum=group.sum.map((v,j)=>v+z.value[j])
}
const src=process.argv[2]
const seeds=JSON.parse(readFileSync(src+'/draw.json')).seeds
const read=name=>gunzipSync(readFileSync(src+'/'+name)).toString().trim()
const totals={all:make(),wide:make(),first_change:make()}
const examples=[]
const checks={snapshots:0,prefixes:0,strict:0}
function audit(trace){
  for(const [n,o]of trace.entries()){
    const a=o.rows.slice(o.garbage_rows)
    while(a.at(-1)===0)a.pop()
    const holes=o.rows.slice(0,o.garbage_rows).reverse().map(x=>Math.log2(x^1023))
    checks.snapshots++
    let pos=n
    for(let j=1;j<=holes.length;j++){
      while(pos<trace.length&&trace[pos].remaining>o.remaining-j)pos++
      const {value}=prices(a,holes.slice(0,j))
      assert(j+value[2]<=pos-n)
      checks.prefixes++
      checks.strict+=Number(value[2]>value[1])
    }
  }
}
for(const [i,seed] of seeds.entries()){
  const name=String(i).padStart(2,'0')
  const rows=read(name+'.jsonl.gz').split('\n').map(r=>JSON.parse(r))
  assert.equal(rows.pop().seed,seed)
  const [choice,alt]=JSON.parse(read(name+'.json.gz'))
  const trace=rows.map(r=>r.observation)
  audit(trace)
  if(choice)audit([...trace.slice(0,choice.t),...alt.trace.map(z=>z[0])])
  const log=JSON.parse(read(name+'.panel.gz'))
  for(const [j,{t,count,v}]of log.entries()){
    const o=rows[t].observation,g=o.garbage_rows,a=o.rows.slice(g)
    while(a.at(-1)===0)a.pop()
    const holes=o.rows.slice(g-count,g).reverse().map(u=>Math.log2(1023^u))
    for(const [k,c]of v.costs.entries()){
      const [p,r,x,y]=c[0].split('/').map(Number)
      const f=forms[types[p]].find(u=>u.r===r&&u.x===x)
      const b=place(a,g,holes[0],f,y)[0]
      const h=holes.slice(Number(y===-1))
      const z=prices(b,h)
      const d=h.length+1
      record(totals.all,z,d,c)
      if(k===v.indices[0]){
        assert(d+z.value[2]<=log.length-j)
        record(totals.wide,z,d,c)
      }
      if(t===choice?.t&&k===v.best){
        const actual=alt.trace.findIndex(([s])=>s.remaining===o.remaining-count)
        assert(d+z.value[2]<=actual)
        record(totals.first_change,z,d,c)
        if(z.value[2]>z.value[1])examples.push({i,t,move:c[0],b,h,...z,prices:c.slice(1),bound:d+z.value[2],actual})
      }
    }
  }
}
console.log(JSON.stringify({checks,totals,examples},null,2))

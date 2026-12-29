// Exploratory finite certificates from the original observation at the switch.
// Failure of the optimistic search needs no motion or kick assumptions.
// Successful routes are replayed with public key primitives.
import {types,forms} from '../last_source/solver.mjs'
import {distance,place,spawn,open} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'

const src=process.argv[2]
const seeds=JSON.parse(readFileSync(src+'/draw.json')).seeds
const read=name=>gunzipSync(readFileSync(src+'/'+name)).toString().trim()
const result=[]
for(const [i,seed]of seeds.entries()){
  const name=String(i).padStart(2,'0')
  const [change]=JSON.parse(read(name+'.json.gz'))
  if(!change)continue
  const {t}=change
  const o=JSON.parse(read(name+'.jsonl.gz').split('\n')[t]).observation
  const {v,count}=JSON.parse(read(name+'.panel.gz')).find(r=>r.t===t)
  const {garbage_rows:g}=o
  const holes=o.rows.slice(g-count,g).reverse().map(r=>Math.log2(r^1023))
  const start=o.rows.slice(g)
  while(start.at(-1)===0)start.pop()
  const q=[o.current,...o.next]
  const limit=Math.min(q.length,count+2)
  function solve(id,mode,deadline){
    const first=id.split('/').map(Number)
    let visits=0
    const failed=new Set()
    function dfs(a,height,d,n,reserve){
      if(d===count)return []
      if(n+count-d>deadline)return null
      const key=[height,d,n,reserve,...a].join('/')
      if(failed.has(key))return null
      visits++
      const h=holes[d],cur=q[n]
      if(mode==='keys'&&!spawn(a,height,h,cur))return null
      for(const yDig of [true,false]){
        if(!yDig&&n+count-d===deadline)continue
        for(const p of new Set([cur,reserve])){
          if(mode==='keys'&&!spawn(a,height,h,p))continue
          for(const f of forms[p]){
            if(yDig&&f.rows[0]!==1<<h)continue
            for(let y=yDig?-1:0;y<=(yDig?-1:a.length);y++){
              if(!n&&(types[first[0]]!==p||first[1]!==f.r||first[2]!==f.x||first[3]!==y))continue
              const b=place(a,height,h,f,y)
              if(!b)continue
              if(mode==='keys'&&!open(a,height,f,y)&&distance(a,height,h,f,y,false)+Number(p!==cur)>40)continue
              const r=dfs(...b,d+Number(yDig),n+1,p===cur?reserve:cur)
              if(r)return [[types.indexOf(p),f.r,f.x,y],...r]
            }
          }
        }
      }
      failed.add(key)
      return null
    }
    const route=dfs(start,g,0,0,o.hold)
    return {visits,route}
  }
  const prices=[v.indices[0],v.best].map(j=>v.costs[j])
  function assess([id]){
    const tests=[]
    for(let l=count;l<=limit;l++){
      const free=solve(id,'free',l)
      const row={l,free:free.visits,possible:!!free.route}
      tests.push(row)
      if(!free.route)continue
      const physical=solve(id,'keys',l)
      row.keys=physical.visits
      if(!physical.route)continue
      const route=physical.route
      const {steps}=replay(o,'',route,false)
      assert.equal(steps.length,l)
      assert.equal(steps.reduce((n,s)=>n+s.digs,0),count)
      assert(steps.every(s=>s.keys.length<=40))
      return {tests,route,inputs:steps.map(s=>s.keys)}
    }
    return {tests}
  }
  const [wide,sub]=prices.map(assess)
  const lo=x=>x.tests.find(r=>r.possible)?.l??limit+1
  const hi=x=>x.route?.length??Infinity
  const verdict=hi(wide)<lo(sub)?'wide':hi(sub)<lo(wide)?'sub':
    hi(wide)===lo(wide)&&hi(sub)===lo(sub)&&hi(wide)===hi(sub)?'equal':'unresolved'
  result.push({i,seed,t,count,limit,holes,o,prices,pool:v.pool,wide,sub,verdict})
}
console.log(JSON.stringify(result,null,1))

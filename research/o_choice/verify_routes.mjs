// Check geometry paths by input reconstruction on the physical O board.
// This adapter does not use the searcher's movement distance tables.
import {panel,mask} from './solve.mjs'
import {types} from '../last_source/solver.mjs'
import {replay} from '../attainable/motion.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const lines=p=>readFileSync(p,'utf8').trim().split('\n')
const raw=lines(process.argv[2]).map(JSON.parse)
const cases=new Map(raw.map(u=>[[u.game,u.t].join('/'),u]))
const inputs=new Map()
for(const {game,t,o} of panel()){
  const k=[game,t].join('/')
  if(cases.has(k))inputs.set(k,o)
}
const result=new Map()
for(const line of lines(process.argv[3])){
  const [game,t,x,y,d,draw,at,...ids]=line.split(' ')
  const k=game+'/'+t,r=cases.get(k),o=inputs.get(k)
  const first='1/0/'+x+'/'+y
  const order=[first,...ids].map(s=>s.split('/').map(Number))
  assert.equal(order.length,1+Number(d))
  let good=0,proof
  for(const p of r.pool)if(mask(p)&draw){
    const w=replay(o,p,order,false)
    if(!w.steps||w.steps.some(u=>u.keys.length>40))continue
    assert.equal(w.steps.filter(s=>s.digs).length,Number(d))
    good|=mask(p)
    proof??=w.steps
  }
  const event=Number(at)
  if(good){
    const m=result.get(k+'/'+first)??{five:0,six:0,next:{}}
    if(d==='5')m.five=1
    else {m.six|=good;m.next[ids[0]]=(m.next[ids[0]]||0)|good}
    result.set(k+'/'+first,m)
    // Rebuild row identities from the stored caps to locate the first
    // removal of an O cell, without relying on the C++ owner table.
    let a=o.rows.slice(o.garbage_rows),labels=new Set(),removed=-1
    for(const [j,s] of proof.entries()){
      const p=order[j],y=p[3]
      const low=Math.min(...s.cells.map(z=>z[0]))
      for(const [i,u]of s.cells)if(y+i-low>=0){
        a[y+i-low]|=1<<u
        if(j===0)labels.add(y+i-low)
      }
      const keep=new Set(),after=[]
      for(let i=0;i<a.length;i++){
        if(a[i]===1023){
          if(labels.has(i)&&removed<0)removed=j
        }else{
          if(labels.has(i))keep.add(after.length)
          after.push(a[i])
        }
      }
      a=after
      labels=keep
      assert.deepEqual(a.filter(Boolean),s.cap)
    }
    assert.equal(removed,event)
  }
  console.log([line,good].join(' '))
}
for(const [k,u]of cases)for(const [id,m]of Object.entries(u.moves))if(id.startsWith('1/')){
  const actual=result.get(k+'/'+id)??{five:0,six:0,next:{}}
  assert.deepEqual(actual,m)
}

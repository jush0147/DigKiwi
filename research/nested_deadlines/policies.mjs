import {types} from '../last_source/solver.mjs'
import {search} from '../first_split/engine.mjs'
import {solve,letters,bit,count,path} from '../one_more_dig/matrix.mjs'
import {menu} from '../one_more_dig/audit.mjs'
import {scalar,residual} from './context.mjs'
import {size,pareto,sum} from './front.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'

// Keep actual actions when adding the independent conditional frontiers.
function choices(table,w){
  let out=[[0,0,{}]]
  for(const [x,entries] of Object.entries(table)){
    const opts=Object.entries(entries).map(([k,[m,v]])=>[w*count[m],sum(v),k])
    if(!opts.length)opts.push([0,0,null])
    out=pareto(out.flatMap(([s,t,keys])=>opts.map(([u,v,k])=>[s+u,t+v,{...keys,[x]:k}])))
  }
  return out
}

function cut(route,goal){
  let d=0
  const i=route.findIndex(a=>(d+=Number(a[3]===-1))===goal)
  assert(i>=0&&i<goal+2)
  return route.slice(0,i+1)
}

export function policies(item,rec) {
  const {z,w,before}=item
  // All conflict examples already have six holes visible at the initiating move.
  assert(!item.revealed)
  const first=w.m.split(',').map(Number)
  const {steps:[opening]}=replay(before,'',[first],false)
  assert.deepEqual(opening.cap,w.cap)
  assert.equal(opening.digs,0)
  const four=search(z,w,'keys')
  const five=solve({...z,h:z.h.slice(0,5)},w)
  assert.deepEqual(menu(five),item.old.roots)
  const {w:width,total}=size(z.mask)
  const options=choices(rec.table,width)
  assert.deepEqual(options.map(([s,t])=>[s,t]),rec.curve)
  const cases=[]
  for(const [s,t,moves]of options){
    const routes={},counts=[0,0,0]
    let locks=0
    for(const x of letters(z.mask)){
      const i=types.indexOf(x)
      if(!(four.mask&bit(x))){assert(!moves[x]);continue}
      const a=five.roots.find(r=>r.step.join('/')===moves[x])
      assert.equal(!!a,!!moves[x])
      const reach=a?scalar(item,x,moves[x]):null
      const fallback=a?cut(path(a,i,letters(a.hit[i])[0]),4):four.proof[i]
      let firstKeys=null
      for(const y of letters(residual(z.mask,x))){
        const j=types.indexOf(y)
        let secondKeys=null
        const b=reach?.roots.filter(r=>r.hit[j]).sort((u,v)=>count[v.hit[j]]-count[u.hit[j]])[0]
        const fivePath=b?cut([a.step,...path(b,j,letters(b.hit[j])[0])],5):
          a&&(a.hit[i]&bit(y))?path(a,i,y):null
        if(b)assert(a.hit[i]&bit(y))
        for(const last of letters(residual(residual(z.mask,x),y))){
          const good=b&&(b.hit[j]&bit(last))
          const route=good?[a.step,...path(b,j,last)]:fivePath||fallback
          const word=x+y+last
          const {steps}=replay(before,word,[first,...route],false)
          assert.deepEqual(steps[0],opening)
          if(firstKeys)assert.deepEqual(steps[1].keys,firstKeys)
          if(secondKeys)assert.deepEqual(steps[2].keys,secondKeys)
          firstKeys=steps[1].keys
          secondKeys=steps[2].keys
          const n=sum(steps.map(v=>v.digs))
          assert.equal(n,good?6:fivePath?5:4)
          assert.equal(steps.at(-1).digs,1)
          assert(route.length<=n+2)
          for(let k=4;k<=n;k++)counts[k-4]++
          locks+=steps.length
          routes[word]=steps.slice(1).map(step=>step.keys)
        }
      }
    }
    assert.deepEqual(counts,[total/count[z.mask]*count[four.mask],s,t])
    cases.push({counts,moves,locks,routes})
  }
  return {panel:item.panel,index:item.i,observation:before,opening,total,cases}
}

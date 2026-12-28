import assert from 'node:assert/strict'
import {solve,count,letters} from '../one_more_dig/matrix.mjs'
import {next,options} from './context.mjs'

export const sum=a=>a.reduce((s,v)=>s+v,0)
export function size(mask) {
  const x=count[mask],y=x===1?7:x-1,w=y===1?7:y-1
  return {x,y,w,total:x*y*w}
}

// Remove dominated pairs, retaining a representative for each distinct vector.
export function pareto(list){
  list.sort((a,b)=>b[0]-a[0]||b[1]-a[1])
  let best=-1
  return list.filter(p=>{
    if(p[1]<=best)return false
    best=p[1]
    return true
  })
}
export function compose(rows){
  let curve=[[0,0]]
  for(const row of Object.values(rows)){
    curve=pareto(curve.flatMap(([s,t])=>row.map(([u,v])=>[s+u,t+v])))
  }
  return curve
}
export function baselineCurve(item,table) {
  const {w}=size(item.z.mask),rows={}
  for(const [x,cell] of Object.entries(table)){
    rows[x]=pareto([[0,0],...Object.values(cell).map(([mask,v])=>[w*count[mask],sum(v)])])
  }
  return {rows,curve:compose(rows)}
}

// The prior certificate is required for both models. Even the relaxed
// search may be restricted to children still possible in the legal game.
export function fast(item,model='keys') {
  const {w}=size(item.z.mask)
  const workspace=new Map(),rows={},kept={}
  const stats={queries:0,states:0,calls:0,bfs:0}
  for(const x of letters(item.z.mask)){
    let best=-1
    const scores=[[0,0]]
    const cand=options(item,x).sort((a,b)=>b.short-a.short)
    kept[x]={}
    for(const a of cand){
      const cap=w*a.short
      if(cap<=best)break
      const {v,b,target}=next(item,x,a.key)
      const r=solve(v,b,model,a.mask,target,workspace)
      assert.equal(r.total,cap)
      stats.queries++
      for(const k of ['states','calls','bfs'])stats[k]+=r.stats[k]
      best=Math.max(best,r.legal)
      kept[x][a.key]=r.legal
      scores.push([cap,r.legal])
    }
    rows[x]=pareto(scores)
  }
  return {rows,curve:compose(rows),kept,stats}
}

export function compare(item,table){
  const base=baselineCurve(item,table)
  const a=fast(item),upper=fast(item,'gravity')
  assert.deepEqual(a.rows,base.rows)
  assert.deepEqual(a.curve,base.curve)
  for(const [x,actions]of Object.entries(a.kept)){
    for(const [key,score] of Object.entries(actions))assert.equal(score,sum(table[x][key][1]))
  }
  const same=JSON.stringify(a.rows)===JSON.stringify(upper.rows)
  return {curve:a.curve,stats:a.stats,same,...(same?{}:{relaxed:upper.rows})}
}

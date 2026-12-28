import assert from 'node:assert/strict'
import {barriers} from './barrier.mjs'
import {starters,variants} from './opening.mjs'
import {observation} from './inputs.mjs'

const sum=a=>a.reduce((x,y)=>x+y,0)
const lines=items=>items.map(v=>JSON.stringify(v)+'\n').join('')
const json=x=>JSON.stringify(x,null,2)+'\n'
const csv=rows=>rows.map(r=>r.join(',')+'\n').join('')
const key=r=>r.id.slice(0,3).join('/')
const loc=r=>key(r)+'/'+r.move

function pairs(rows) {
  const types={},reversals=new Set()
  const out=[['decision','a','b','relation','a_score','b_score','total']]
  for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++){
    let a=rows[i],b=rows[j],u=i,v=j
    if(key(a)!==key(b))continue
    assert.equal(a.total,b.total)
    if(a.M<b.M){a=rows[j];b=rows[i];u=j;v=i}
    const rel=a.M===b.M?(a.K===b.K?'same':'otherK'):(a.M&b.M)===b.M?'superset':'incomparable'
    const diff=a.keys[1]-b.keys[1]
    const tally=types[rel]??={more:0,equal:0,less:0}
    tally[diff>0?'more':diff<0?'less':'equal']++
    if(rel==='superset'&&diff<0)reversals.add(key(a))
    out.push([key(a),u,v,rel,a.keys[1],b.keys[1],a.total])
  }
  return {types,reversedAt:[...reversals],out}
}

function summarize(rows,work){
  const {types,reversedAt}=pairs(rows)
  const info=rows.filter(r=>r.keys[0]!==r.keys[2]).map(r=>[r.id,r.keys,r.total])
  const totals=which=>Object.fromEntries(['states','calls','bfs','edges'].map(k=>
      [k,sum(work.map(r=>r[which][k]))]))
  return {rows:rows.length,decisions:new Set(rows.map(key)).size,
    unresolved:rows.filter(r=>!r.match).length,freeDiff:rows.filter(r=>!r.sameFree).length,
    overestimate:rows.filter(r=>r.free[1]>r.keys[1]).length,
    positive:rows.filter(r=>r.keys[1]).length,
    verified:sum(rows.map(r=>r.verified)),locks:sum(rows.map(r=>r.locks)),
    types,reversedAt,info,shared:totals('shared'),separate:totals('separate')}
}

function table(rows) {
  return csv([['index','panel','game','locked','j','opening','bag','M','K','total',
               'fixed','legal','earlyY','gravity_legal','free_legal','all_roots_match','paths','locks'],
    ...rows.map((r,i)=>[i,...r.id,r.move.replaceAll(',','/'),r.bag,r.M,r.K,r.total,
      ...r.keys,r.gravity[1],r.free[1],+r.match,r.verified,r.locks])])
}

function sensitivity(tied,reference) {
  const group=Object.fromEntries(tied.map(r=>[r.index,r]))
  const list=pairs(reference).out.slice(1).filter(r=>r[3]==='same'&&reference[r[1]].M)
  const expected=[...new Set(list.flatMap(r=>[r[1],r[2]]))].sort((a,b)=>a-b)
  assert.deepEqual(tied.map(r=>r.index),expected)
  for(const r of tied){
    assert.deepEqual(r.id,reference[r.index].id)
    assert.equal(r.scores[+r.holes[4]],reference[r.index].keys[1])
  }
  const output=[['decision','a','b','total','min_A_minus_B','max_A_minus_B','n_holes']]
  const flips=new Set(),full=new Set()
  for(const [decision,i,j,,,,total] of list){
    const a=group[i],b=group[j]
    assert.equal(a.holes,b.holes)
    const delta=a.scores.flatMap((v,k)=>v===null?[]:[v-b.scores[k]])
    const lo=Math.min(...delta),hi=Math.max(...delta)
    if(lo<0&&hi>0)flips.add(decision)
    if(lo===-total&&hi===total)full.add(decision)
    output.push([decision,i,j,total,lo,hi,delta.length])
  }
  const n=p=>output.slice(1).filter(p).length
  return {output,results:{candidates:tied.length,instances:sum(tied.map(r=>r.scores.filter(v=>v!==null).length)),
    rootGaps:tied.filter(r=>r.gaps.length).map(r=>[r.index,r.gaps.map(v=>v.c)]),
    pairs:list.length,decisions:new Set(list.map(r=>r[0])).size,
    flips:n(r=>r[4]<0&&r[5]>0),flipAt:[...flips],
    full:n(r=>r[4]===-r[3]&&r[5]===r[3]),fullAt:[...full]}}
}

function case29(rows,tied) {
  assert.deepEqual(rows.map(r=>r.a),starters())
  assert.equal(rows.length,43)
  const table=rows.map(r=>[...variants].map(h=>r.values[h].score))
  const totals=table.map(sum)
  const best=[...variants].map((h,j)=>Math.max(...table.map(v=>v[j])))
  const choose=[...variants].map(h=>+h>=8?6:8)
  assert.deepEqual(choose.map((i,j)=>table[i][j]),best)
  assert.equal(sum(best),262)
  assert.equal(Math.max(...totals),240)
  for(const i of [39,40,41]){
    const r=tied.find(x=>x.index===i)
    assert.deepEqual(table[+r.move.split(',')[2]],r.scores.filter(v=>v!==null))
  }
  const results={observation:observation('blind',29,99).observation,
    holes:variants,best,choose,adaptive:sum(best),fixed:Math.max(...totals),
    fixedO:Math.max(...totals.slice(0,9)),fixedIndex:totals.indexOf(Math.max(...totals)),
    rootGaps:sum(rows.flatMap(v=>Object.values(v.values).map(r=>+r.rootGap)))}
  const output=csv([['index','piece','rotation','x','y',...[...variants].map(h=>'h'+h),'sum'],
    ...rows.map(({a},i)=>[i,a.piece,...a.step.slice(1),...table[i],totals[i]])])
  return {results,output}
}

export function report(logs) {
  const data={}
  for(const [name,items] of Object.entries(logs)){
    if(name==='tied'){data.tied=items.sort((a,b)=>a.index-b.index);continue}
    data[name]=items.sort((a,b)=>a[0]-b[0]).map(([i,r],j)=>{assert.equal(i,j);return r})
  }
  const {reference,partial,split,refwork,partwork,tied,opening}=data
  assert.deepEqual([reference.length,partial.length,split.length],[186,252,3])
  for(const [rows,work]of [[reference,refwork],[partial,partwork]]){
    assert.equal(rows.length,work.length)
    for(const [i,r]of rows.entries()){
      assert.deepEqual(r.id,work[i].id)
      assert.deepEqual(r.stats,work[i].shared)
    }
  }
  const common=new Map(reference.map(r=>[loc(r),r]))
  const overlap=partial.filter(r=>common.has(loc(r)))
  assert.equal(overlap.length,28)
  for(const r of overlap)assert.deepEqual(r.roots,common.get(loc(r)).roots)
  const stats=sensitivity(tied,reference),board=case29(opening,tied)
  const summary={reference:summarize(reference,refwork),partial:summarize(partial,partwork),
    overlap:overlap.length,split:split.map(r=>[r.keys,r.total]),sweep:stats.results,board:board.results}
  assert([...reference,...partial,...split].every(r=>r.match))
  const barriersData=barriers(reference,partial)
  const files={'summary.json':json(summary),'barriers.json':json(barriersData),
    'reference.csv':table(reference),'partial.csv':table(partial),
    'reference_pairs.csv':csv(pairs(reference).out),'partial_pairs.csv':csv(pairs(partial).out),
    'sensitivity.csv':csv(stats.output),'board29.csv':board.output}
  for(const [key,items]of Object.entries(data)) files[key+'.jsonl']=lines(items)
  return files
}

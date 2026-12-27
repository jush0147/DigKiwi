import {plan,predict} from '../../deploy/physics.mjs'
import rules from '../../support/guideline.json' with {type:'json'}
import {search, screen} from './engine.mjs'
import {relaxed} from '../last_source/geometry.mjs'
import {replay} from '../attainable/motion.mjs'
import {types} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'

function same(a,b){ return a.mask===b.mask && a.until===b.until }
function union(a) {return a.reduce((s,k)=>s|k,0)}
function letters(mask){return [...types].filter((p,i)=>mask>>i&1)}
export function initial(z,w,x) {
  const holes=[...z.h].map(Number)
  while(holes.length<w.g)holes.push(holes.at(-1)===0?1:0)
  assert.equal(holes.length,w.g)
  const rows=holes.reverse().map(h=>1023^(1<<h)).concat(w.cap)
  while(rows.length<20)rows.push(0)
  return {current:z.q[0],hold:z.held,next:[...z.q.slice(1),x],
          locked:z.t+1,remaining:25-z.dig,garbage_rows:w.g,rows}
}

export function testRow(record) {
  const [group,i,t,j,z,w]=record
  const {stage,tests,lo,hi}=screen(z,w)
  const forced=stage==='open'
  const a=forced?search(z,w,'keys'):lo
  const b=forced?search(z,w,'gravity'):hi
  assert(!(lo.mask&~a.mask) && !(a.mask&~b.mask) && !(b.mask&~hi.mask))
  if(a.mask===lo.mask)assert(lo.until<=a.until)
  if(a.mask===b.mask)assert(a.until<=b.until)
  if(b.mask===hi.mask)assert(b.until<=hi.until)
  if(w.mask!==undefined)assert(!(w.mask&~a.mask))
  const paths={},verified=same(a,b)
  let shared,locks=0
  for(const x of letters(a.mask)){
    const route=a.proof[types.indexOf(x)]
    const {steps}=replay(initial(z,w,x),'',route,false)
    assert(steps&&steps.length===route.length&&steps.length<=6)
    assert.equal(steps.at(-1).digs,1)
    assert.equal(steps.reduce((s,y)=>s+y.digs,0),4)
    const prefix=route.slice(0,a.until)
    if(shared)assert.deepEqual(shared,prefix)
    shared=prefix
    paths[x]=route
    locks+=steps.length
  }
  return {
    row:[group,i,t,j,w.m.replaceAll(',','/'),z.mask,w.mask??'',stage,lo.mask,lo.until,hi.mask,hi.until,
         a.mask,a.until,b.mask,b.until,+verified,tests.reduce((s,e)=>s+e[3],0),
         forced?a.counts.visits:0,forced?b.counts.visits:0,
         forced?a.counts.walks+b.counts.walks:0,letters(a.mask).length,locks],
    paths
  }
}

function signature(move) {
  const [k,r,x,y]=move
  const m=rules.minos[types[k]]
  let cells=m.coords
  for(let j=0;j<r;j++)cells=cells.map(([u,v])=>[m.width-1-v,u])
  const low=Math.min(...cells.map(c=>c[0]))
  const left=Math.min(...cells.map(c=>c[1]))
  const rows=[]
  for(const [u,v]of cells)rows[u-low]|=1<<(x+v-left)
  return [types[k],y,...rows].join('/')
}

// Check the public initiating lock and all letters on the same observation.
// The independent hand-shape enumerator may place through walls.
export function example(z,baseline) {
  const o=baseline.observation
  assert.equal(o.locked,107)
  assert.equal(o.locked,z.t)
  assert.equal(o.current,'T')
  assert.equal(o.hold,'L')
  assert.equal(o.next.join(''),z.q)
  assert.equal(z.held,'T')
  assert.equal(z.mask,baseline.mask)
  assert.equal(z.mask,124)
  assert.equal(z.h,o.rows.slice(0,9).reverse().slice(0,5).map(r=>Math.log2(1023^r)).join(''))
  const evidence={}
  for(const [tag,w] of Object.entries({A:z.opts[0],B:z.opts[4],Wide:z.wide})){
    const opening=w.m.split(',').map(Number)
    const {steps:[init]}=replay(o,'',[opening],false)
    assert.deepEqual(init.cap,w.cap)
    assert.equal(init.piece,'L')
    assert.equal(init.digs,0)
    assert.equal(w.g,9)
    if(tag==='Wide'){
      const v=predict(o,plan(o,baseline.decision))
      assert.equal(v.garbage_rows,w.g)
      assert.deepEqual(v.expected.slice(w.g).filter(Boolean),w.cap)
    }
    const inner=search(z,w,'drop',true)
    const outer=search(z,w,'free',true)
    assert.deepEqual(inner.atRoot,outer.atRoot)
    assert(same(inner,outer))
    const roots={},counts={},paths={}
    for (const x of letters(z.mask)) {
      const e=relaxed(z,w,x)
      const counter={}
      for(const p of e.winners){
        counter[p[0]]=(counter[p[0]]||0)+1
        roots[p[0]]=(roots[p[0]]||0)|(1<<types.indexOf(x))
      }
      counts[x]={visited:e.states,ways:e.winners.length,first:counter}
    }
    const expected=Object.fromEntries(inner.atRoot.map(e=>[signature(e.step),e.hit]))
    assert.deepEqual(Object.entries(roots).sort(),Object.entries(expected).sort())
    assert.equal(union(Object.values(roots)),inner.mask)
    for(const x of letters(inner.mask)) {
      const route=inner.proof[types.indexOf(x)]
      const {steps}=replay(o,x,[opening,...route],false)
      assert.equal(steps.length,7)
      assert.deepEqual(steps[0].keys,init.keys)
      assert.equal(steps.reduce((n,s)=>n+s.digs,0),4)
      assert.equal(steps[6].digs,1)
      paths[x]={route,steps:steps.slice(1).map(s=>[s.piece,s.keys,s.digs,s.cap])}
    }
    const firstGroups={}
    for(const x of letters(inner.mask)){
      const p=paths[x],s=p.steps[0][0]
      const common=p.steps.slice(0,5)
      if(firstGroups[s])assert.deepEqual(firstGroups[s],common)
      firstGroups[s]=common
    }
    if(tag==='Wide')for (const p of Object.values(paths))assert.deepEqual(p.steps,paths.T.steps)
    evidence[tag]={opening,buttons:init.keys,board:w.cap,mask:inner.mask,until:inner.until,
                   roots:inner.atRoot,counts,paths}
  }
  const {A,B,Wide}=evidence
  assert.deepEqual([A.mask,A.until,B.mask,B.until,Wide.mask,Wide.until],[108,0,108,5,124,6])
  assert.deepEqual(A.roots.map(r=>[types[r.step[0]],r.hit]),[['S',76],['T',96]])
  return {observation:o,original:baseline.decision,options:evidence}
}

const header='group i t j move bag cycle stage lower k_lower upper k_upper playable k_playable relaxed k_relaxed exact screen_visits key_visits gravity_visits walks routes locks'.split(' ')
function describe(records) {
  const rows=records.map(x=>x.row)
  const tally=(k,values)=>Object.fromEntries(values.map(v=>[v,rows.filter(r=>r[k]===v).length]))
  const sum=k=>rows.reduce((s,r)=>s+r[k],0)
  return {
    candidates:rows.length,
    games:new Set(rows.map(r=>r.slice(0,2).join())).size,
    decisions:new Set(rows.map(r=>r.slice(0,3).join())).size,
    stages:tally(7,['quick','capped','drop','open']),
    unresolved:rows.length-sum(16),depth:tally(13,[-1,0,1,2,3,4,5,6]),
    visits:[sum(17),sum(18),sum(19)], walks:sum(20), routes:sum(21), locks:sum(22)
  }
}
export function collect(panels){
  const old=[],partial=[]
  for(const group of ['blind','dev']){
    const [selected,inspected]=panels[group]
    for(const [i,z]of selected.entries())if(z)
      for(const [j,w]of [z.wide,...z.opts].entries())old.push([group,i,z.t,j,z,w])
    for(const [i,items]of inspected.entries())for(const z of items)
      for(const [j,w]of z.opts.entries())
        if(w.mask && w.mask!==z.mask && (z.mask&(z.mask-1)))partial.push([group,i,z.t,j,z,w])
  }
  return {old,partial}
}
export function results(old,partial,ref,detail) {
  const prior=ref.trim().split(/\r?\n/).slice(1).map(x=>x.split(','))
  assert.equal(old.length,prior.length)
  for(const [n,{row:r}]of old.entries()){
    const s=prior[n]
    assert.deepEqual([r[0],r[1],r[2],r[3],r[5],r[12],r[13]],
      [s[0]==='panel'?'blind':'dev',+s[1],+s[3],['Wide','Hi','Lo'].indexOf(s[2]),+s[4],+s[8],+s[11]])
  }
  function id(r){return [r[0],r[1],r[2],r[4]].join(',')}
  const a=new Set(old.map(v=>id(v.row)))
  const overlap=partial.filter(v=>a.has(id(v.row))).length
  const s={reference:describe(old),partial:describe(partial),overlap}
  const files={}
  for(const [name,values]of Object.entries({reference:old,partial})){
    files[name+'.csv']=[header,...values.map(x=>x.row)].map(v=>v.join(',')).join('\n')+'\n'
    files[name+'.json']=JSON.stringify(values.map(x=>x.paths))+'\n'
  }
  files['summary.json']=JSON.stringify(s,null,2)+'\n'
  files['case41.json']=JSON.stringify(detail,null,2)+'\n'
  return files
}

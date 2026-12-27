import assert from 'node:assert/strict'
import { replay } from '../attainable/motion.mjs'
import { solve, types, forms, mass } from './solver.mjs'
import { example } from './geometry.mjs'

function origin(z,w,x) {
  // Reconstruct only the rows in the query. Fill bottom padding with
  // any nonrepeating garbage since it can never be reached by dig four.
  const holes=[...z.h].map(Number)
  while (holes.length<w.g) holes.push(holes.at(-1)===0?1:0)
  assert.equal(holes.length,w.g)
  const rows=holes.reverse().map(h=>1023^(1<<h)).concat(w.cap)
  while (rows.length<20) rows.push(0)
  return {current:z.q[0],hold:z.held,next:[...z.q.slice(1),x],
          locked:z.t+1,remaining:25-z.dig,garbage_rows:w.g,rows}
}
function certify(z,w,p,route,mode="pace") {
  const {steps}=replay(origin(z,w,p),'',route,false)
  assert(steps && steps.length===route.length)
  assert.equal(steps.reduce((n,s)=>n+s.digs,0),4)
  if (mode!=="pace") {
    assert.equal(steps.length,6)
    if (Array.isArray(mode)) {
      assert.equal(steps.slice(0,3).reduce((n,s)=>n+s.digs,0),mode[0])
      assert.equal(mass(steps[2].cap),mass(w.cap)+12-mode[0]-10*mode[1])
    } else if(mode!=='balance')assert.equal(steps.slice(0,3).reduce((n,s)=>n+s.digs,0),2)
    if(mode==='both')assert.equal(mass(steps[2].cap),mass(w.cap))
    if(mode!=='timing')assert.equal(mass(steps[5].cap),mass(w.cap))
  } else assert.equal(steps.at(-1).digs,1)
  assert(steps.length<=6)
  return steps.map(s=>s.keys)
}
function letters(mask) {return [...types].filter((p,i)=>mask>>i&1).join('')}
function contains(set,subset) {return (set&subset)===subset}

const headings='group i arm t bag both timing balance pace seven fixed joint last witnesses'.split(' ')

function exact(z,w,mode,need,delay=0){
  const x=solve(z,w,false,need,delay,mode)
  if (x.mask!==need) assert.equal(x.mask,solve(z,w,true,need,delay,mode).mask)
  return x
}
function profile(z,w,mode,need,totals,delay=0) {
  const v=exact(z,w,mode,need,delay)
  for (const p of letters(v.mask)) {
    const route=v.witness[p]
    const ks=certify(z,w,p,route,mode)
    totals.paths++
    totals.locks+=ks.length
  }
  return v
}
function joint(z,w,mask) {
  if (!mask) return -1
  if (letters(mask).length===1) return 6
  // Preserve the entire set of successful last types. Test a six-move
  // commitment first. A single path cannot use two different fresh types.
  for (let delay=6;delay>0;delay--) {
    const x=exact(z,w,'pace',mask,delay)
    if (!x.mask) continue
    assert.equal(x.mask,mask)
    let prefix
    for (const p of letters(mask)) {
      const route=x.witness[p]
      certify(z,w,p,route)
      const tokens=route.slice(0,delay)
      if (prefix) assert.deepEqual(prefix,tokens)
      prefix=tokens
    }
    return delay
  }
  return 0
}

function commonO(z,w,result,totals) {
  const route=result.witness.O
  if (!route) return 0
  assert.equal(result.mask,127)
  // An O solution that reaches lock six must swap. A known completion
  // before lock six already ignores X. Replay these exact landings.
  if (route.length===6) assert.notEqual(types[route[5][0]],'O')
  for (const p of types) {
    const ks=certify(z,w,p,route)
    totals.transfers++
    totals.transferLocks+=ks.length
  }
  return 1
}
function examine(group,i,z,totals) {
  const rows=[], proof=[]
  for (const [arm,w] of Object.entries({Wide:z.wide,Hi:z.opts[0],Lo:z.opts[1]})) {
    const both=profile(z,w,'both',z.mask,totals)
    if (arm!=='Wide') assert.equal(both.mask,w.mask)
    const pace=profile(z,w,'pace',127,totals)
    const available=pace.mask & z.mask
    assert(contains(available,both.mask))
    const fixed=commonO(z,w,pace,totals)
    const deadline=fixed?6:joint(z,w,available)
    const last=fixed?6:joint(z,w,pace.mask)
    let timing='',balance=''
    if (arm==='Wide') {
      timing=profile(z,w,'timing',z.mask,totals).mask
      balance=profile(z,w,'balance',z.mask,totals).mask
      for (const m of [timing,balance]) {
        assert(contains(available,m))
        assert(contains(m,both.mask))
      }
    }
    const lettersOut=letters(available)
    rows.push([group,i,arm,z.t,z.mask,both.mask,timing,balance,available,pace.mask,fixed,deadline,last,lettersOut])
    proof.push([group,i,arm,pace.witness])
  }
  return {rows,proof}
}

function splitTest(group,i,z,control,totals) {
  const masks=[],proofs=[]
  for (const digs of [1,2,3]) for (const clears of [0,1,2]) {
    const mode=[digs,clears]
    const v=profile(z,z.wide,mode,z.mask,totals)
    masks.push(v.mask)
    if (v.mask) proofs.push([group,i,digs,clears,v.witness])
  }
  assert.equal(masks[4],control[5])
  assert.equal(masks.reduce((a,b)=>a|b),control[7])
  return {row:[group,i,z.mask,...masks],proofs}
}

function opening(row,z,w) {
  const o=row.observation
  assert.equal(o.locked,z.t)
  assert.equal(o.next.join(''),z.q)
  assert.equal(row.mask,z.mask)
  const [step]=replay(o,'',[w.m.split(',').map(Number)],false).steps
  assert.deepEqual(step.cap,w.cap)
  assert.equal(step.digs,z.dig)
  assert.equal(step.piece===o.current?o.hold:o.current,z.held)
  const holes=o.rows.slice(0,o.garbage_rows).reverse().slice(z.dig,z.dig+5)
  assert.equal(holes.map(r=>Math.log2(1023^r)).join(''),z.h)
  return step.keys
}
function describe(z,w,x,route) {
  const o=origin(z,w,x)
  const {steps}=replay(o,'',route,false)
  let digs=0
  return steps.map((s,i)=>({
    piece:s.piece,keys:s.keys,digs:digs+=s.digs,cells:mass(s.cap),
    ordinary:(mass(w.cap)+4*(i+1)-digs-mass(s.cap))/10,cap:s.cap
  }))
}

export function demo(dev,panel,row34,row7) {
  const a=dev[34],b=panel[7]
  const u=a.opts[0],v=b.wide
  const shared=exact(a,u,'pace',127).mask
  assert.equal(shared,5)
  const adaptive=exact(a,u,'pace',shared,2)
  assert.equal(adaptive.mask,5)
  assert.equal(exact(a,u,'pace',shared,3).mask,0)
  const {I,T}=adaptive.witness
  assert.deepEqual(I.slice(0,2),T.slice(0,2))
  const route=exact(b,v,[2,2],b.mask)
  assert.equal(route.mask,b.mask)
  assert.deepEqual(route.witness.S,route.witness.Z)
  assert.equal(exact(b,v,'both',b.mask).mask,0)
  const third=dev[4],opt=third.opts[0]
  const noO=exact(third,opt,'pace',127)
  assert.equal(third.mask,21)
  assert.equal(noO.mask,117)
  assert.equal(joint(third,opt,21),5)
  const t=exact(third,opt,'pace',21,5).witness
  return {
    square:Object.fromEntries(Array.from({length:10},(_,col)=>[col,
      [...types].filter(p=>!forms[p].some(f=>f.rows[0]===(1<<col))).join('')])),
    dev34:{t:a.t,keys:opening(row34,a,u),source:a.q,hold:a.held,holes:a.h,
      cap:u.cap,I:describe(a,u,'I',I),T:describe(a,u,'T',T),upper:example(a)},
    panel07:{t:b.t,keys:opening(row7,b,v),source:b.q,hold:b.held,holes:b.h,
      cap:v.cap,steps:describe(b,v,'S',route.witness.S)},
    dev04:{t:third.t,source:third.q,hold:third.held,holes:third.h,cap:opt.cap,
      routes:Object.fromEntries([...'ITZ'].map(x=>[x,describe(third,opt,x,t[x])]))}
  }
}
function number(rows,pred) { return rows.filter(pred).length }
function summary(rows,g) {
  const w=rows.filter(x=>x[2]==='Wide')
  const counts=col=>[number(w,x=>x[col]===0),number(w,x=>x[col]!==0&&x[col]!==x[4]),number(w,x=>x[col]===x[4])]
  const n=w.filter(x=>!x[5])
  const held=rows.filter(x=>x[8]&&letters(x[8]).length>=2)
  return {
    group:g, matched:w.length,wideNoneSomeAll:{both:counts(5),timing:counts(6),balance:counts(7),pace:counts(8)},
    lostBoth:n.length,recoverAll:number(n,x=>x[8]===x[4]),
    recoverBalanced:number(n,x=>x[7]===x[4]),
    allSevenByO:number(rows,x=>x[10]),positive:number(rows,x=>x[8]),
    multiWin:held.length,sharedLengths:Object.fromEntries([2,5,6].map(d=>[d,number(held,x=>x[11]===d)]))
  }
}
function veto(rows,paired) {
  const [header,...body]=paired.trim().split(/\r?\n/)
  const fields=header.split(',')
  const records=body.map(line=>Object.fromEntries(line.split(',').map((v,i)=>[fields[i],v])))
  const sample=[]
  for (let t=0;t<rows.length;t+=3) {
    const [w,h,l]=rows.slice(t,t+3)
    if(w[0]!=='panel')continue
    const r=records[w[1]]
    assert.equal(+r.i,w[1])
    assert.equal(+r.active,1)
    assert.equal(+r.t,w[3])
    assert.equal(+r.hi_mask,h[5])
    assert.equal(+r.lo_mask,l[5])
    const bit=1<<types.indexOf(r.unseen)
    assert(bit&w[4])
    for(const [arm,k] of [[w,'wide'],[h,'hi'],[l,'lo']]){
      if(+r[k+'6']>=4)assert(arm[8]&bit)
      if(+r[k+'_both'])assert(arm[5]&bit)
    }
    if(!w[5]&&h[5]===w[4])sample.push(r)
  }
  const cols=['wide6','hi6','wide12','hi12','wide24','hi24','wide','hi']
  return {indices:sample.map(x=>+x.i),sums:Object.fromEntries(cols.map(k=>[k,sample.reduce((s,r)=>s+Number(r[k]),0)]))}
}

export function audit(input,row34,row7,paired) {
  const rows=[],proof=[],cross=[],points=[]
  const totals={paths:0,locks:0,transfers:0,transferLocks:0}
  const extra={paths:0,locks:0}
  for(const group of ['panel','dev']) {
    for (const [i,z] of input[group].entries()) if(z) {
      const e=examine(group,i,z,totals)
      const f=splitTest(group,i,z,e.rows[0],extra)
      rows.push(...e.rows)
      proof.push(...e.proof)
      cross.push(f.row)
      points.push(...f.proofs)
    }
  }
  const cases=demo(input.dev,input.panel,row34,row7)
  const groups=['panel','dev','all'].map(g=>summary(rows.filter(r=>g==='all'||r[0]===g),g))
  const sums={totals,extra,groups,veto:veto(rows,paired)}
  const pivot='group i bag d1r0 d1r1 d1r2 d2r0 d2r1 d2r2 d3r0 d3r1 d3r2'.split(' ')
  const csv=(cols,data)=>[cols,...data].map(row=>row.join(',')).join('\n')+'\n'
  return {
    'results.csv':csv(headings,rows),'splits.csv':csv(pivot,cross),
    'pace.json':JSON.stringify(proof)+'\n','splits.json':JSON.stringify(points)+'\n',
    'examples.json':JSON.stringify(cases,null,2)+'\n',
    'summary.json':JSON.stringify(sums,null,2)+'\n'
  }
}

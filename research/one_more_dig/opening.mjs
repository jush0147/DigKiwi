import assert from 'node:assert/strict'
import {observation,records} from './inputs.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {place,distance} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {solve,letters,count,path} from './matrix.mjs'
import {menu} from './audit.mjs'

export const variants='013456789'
const {z}=records('reference')[39]
const {observation:o}=observation('blind',29,99)
assert.deepEqual([o.current,o.hold,o.next.join(''),o.garbage_rows,o.rows.slice(5).filter(Boolean)],
                 ['O','L','SZITJ',5,[960]])
assert.equal(z.h,'20424')
assert.equal(z.mask,95)
export function starters(){
  const all=[]
  for(const p of ['O','L'])for(const f of forms[p])for(let y=-1;y<=1;y++){
    if(y<0&&f.rows[0]!==4)continue
    const b=place([960],5,2,f,y)
    if(!b)continue
    const [cap,g]=b
    const step=[types.indexOf(p),f.r,f.x,y]
    assert(distance([960],5,2,f,y,false)+Number(p==='L')<=40)
    const {steps:[s]}=replay(o,'',[step],false)
    assert.deepEqual(s.cap,cap)
    all.push({step,piece:p,buttons:s.keys,held:p==='O'?'L':'O',dig:Number(y===-1),cap,g})
  }
  return all
}

// Count the opening in the new deadline of eight. The hypothetical
// fifth hole is visible before the opening. Both new letters are hidden.
export function test(a,c) {
  const v={...z,h:('2042'+c).slice(a.dig),held:a.held,dig:a.dig}
  const r=solve(v,a)
  const g=solve(v,a,'gravity')
  const m=menu(r),u=menu(g)
  for(const [s,row] of Object.entries(m))assert(row.every((y,i)=>!(y&~u[s][i])))
  assert.equal(r.legal,g.legal)
  const obs={...o,rows:o.rows.slice()}
  obs.rows[0]=1023^(1<<Number(c))
  const results={},roots={}
  for(const x of letters(z.mask)){
    const k=types.indexOf(x)
    const best=r.roots.filter(b=>b.hit[k]).sort((a,b)=>count[b.hit[k]]-count[a.hit[k]])[0]
    if(!best)continue
    for(const y of letters(best.hit[k])){
      const route=path(best,k,y)
      const {steps}=replay(obs,x+y,[a.step,...route],false)
      assert(steps.length<=8)
      assert.deepEqual(steps[0].keys,a.buttons)
      assert.deepEqual(steps[0].cap,a.cap)
      assert.equal(steps.at(-1).digs,1)
      assert.equal(steps.reduce((s,t)=>s+t.digs,0),5)
      if(roots[x])assert.deepEqual(roots[x],steps[1].keys)
      roots[x]=steps[1].keys
      results[x+y]=route
    }
  }
  assert.equal(Object.keys(results).length,r.legal)
  return {score:r.legal,rootGap:JSON.stringify(m)!==JSON.stringify(u),results}
}

import assert from 'node:assert/strict'
import {solve,letters,count,path,bit} from './matrix.mjs'
import {types} from '../last_source/solver.mjs'
import {initial} from '../first_split/check.mjs'
import {replay} from '../attainable/motion.mjs'

export const menu=r=>Object.fromEntries(r.roots.map(u=>[u.step.join('/'),u.hit]))
const sum=a=>a.reduce((s,m)=>s+count[m],0)
const strip=r=>[r.fixed,r.legal,r.oracle]
export function audit({id,z,w,M,K,paths}) {
  assert.equal(z.t%7,7-count[z.mask])
  assert([...z.q.slice(5-Math.min(5,z.t%7))].every(p=>!(bit(p)&z.mask)))
  assert([...z.h].every((p,i)=>p!==z.h[i+1]))
  const a=solve(z,w),b=solve(z,w,'free')
  const m=menu(a),f=menu(b)
  const exact=JSON.stringify(m)===JSON.stringify(f)
  const upper=exact?b:solve(z,w,'gravity')
  const u=menu(upper)
  for(const [moves,cover] of [[m,u],[u,f]])for(const [step,mask] of Object.entries(moves))
    assert(mask.every((v,i)=>!(v&~cover[step][i])))
  const proofs={},first={}
  let verified=0,locks=0,wins=0
  for(const x of letters(z.mask)){
    const k=types.indexOf(x)
    assert.equal(a.all[k],(z.mask^bit(x))||127)
    assert.equal(!!(M&bit(x)),!!paths[x])
    const ranked=a.roots.filter(r=>r.hit[k]).sort((l,r)=>count[r.hit[k]]-count[l.hit[k]])
    const r=ranked[0]
    if(r)assert(M&bit(x))
    if(!(M&bit(x)))continue
    // A five-dig winner has a prefix hitting four before Y can enter
    // play. Reuse that prefix for every other Y on the same X branch.
    const win=r?r.hit[k]:0
    wins+=count[win]
    const route=r?path(r,k,letters(win)[0]):paths[x]
    let d=0
    const pivot=route.findIndex(s=>(d+=Number(s[3]===-1))===4)
    assert(pivot>=3&&pivot<6)
    const fallback=route.slice(0,pivot+1)
    let button=null
    for(const y of letters(a.all[k])){
      const ok=!!(win&bit(y))
      const use=ok?path(r,k,y):fallback
      const {steps}=replay(initial(z,w,x),y,use,false)
      assert(steps&&steps.length<=6+Number(ok))
      assert.equal(steps.at(-1).digs,1)
      assert.equal(steps.reduce((s,v)=>s+v.digs,0),4+Number(ok))
      if(button)assert.deepEqual(steps[0].keys,button)
      button=steps[0].keys
      verified++
      locks+=steps.length
      if(ok)proofs[x+y]=use
    }
    first[x]={step:route[0],buttons:button,win,fallback}
  }
  assert.equal(wins,a.legal)
  assert.equal(sum(a.all),a.total)
  assert.equal(verified,count[M]*(count[z.mask]===1?7:count[z.mask]-1))
  return {id,move:w.m,M,K,bag:z.mask,total:a.total,keys:strip(a),gravity:strip(upper),free:strip(b),
    match:JSON.stringify(m)===JSON.stringify(u),sameFree:exact,stats:a.stats,verified,locks,
    roots:m,upper:JSON.stringify(m)===JSON.stringify(u)?undefined:u,first,proofs}
}

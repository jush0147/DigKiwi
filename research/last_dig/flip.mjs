// Account for each winning cell of the unique first-move reversal.
import {readFileSync,writeFileSync} from 'node:fs'
import {compile} from './cut.mjs'
import {signals} from './signals.mjs'
import {types} from '../last_source/solver.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import assert from 'node:assert/strict'
const dest=process.argv[2]
const {disjoint}=JSON.parse(readFileSync(dest+'/report.json'))
assert.equal(disjoint.length,1)
const [{i,t,o,arms}]=disjoint
prepare()
const rep=compile(o),paths=new Map(),moves={}
function visit(n,path){
  if(!n.children)paths.set(n,path)
  else for(const c of n.children)visit(c,path.concat(c.move))
}
visit(rep.tree,[])
const result=signals(o,rep,{inspect(n,j,k,a,u,c,m){
  if(!m.some(Boolean))return
  const path=paths.get(n),first=path[0]
  const z=moves[first]??={path,groups:{}}
  assert.deepEqual(path,z.path)
  const w=rep.W[j],id=w+String(k).padStart(2,'0')
  let pool=o.last
  for(const x of w)pool=pool.replace(x,'')||types
  const at=z.groups[id]??=[]
  at.push({a:a.a,g:a.g,u:types[u],current:types[c]??'',pool,
           wins:m.map(v=>[...'0123456789'].filter(h=>v>>h&1).join(''))})
}})
assert.deepEqual(arms,result.arms)
for(const [move,z]of Object.entries(moves)){
  const total=[0,0,0,0]
  for(const options of Object.values(z.groups)){
    // Drop losing endpoints. Once on this unique prefix we can
    // choose the best response for each allowed signal value.
    const best=total.map(()=>new Map())
    for(const {pool,wins}of options){
      const local=total.map(()=>new Map())
      for(const [j,x]of [...pool].entries())for(const h of wins[j]){
        for(const [b,key]of ['',x,h,x+h].entries()){
          const w=local[b]
          w.set(key,(w.get(key)||0)+1)
        }
      }
      for(const [b,w]of local.entries())for(const [k,v]of w)best[b].set(k,Math.max(v,best[b].get(k)||0))
    }
    for(const [b,w]of best.entries())for(const v of w.values())total[b]+=v
  }
  assert.deepEqual(total,arms[move])
  z.total=total
}
writeFileSync(dest+'/flip.json',JSON.stringify({i,t,o,moves},null,1)+'\n')

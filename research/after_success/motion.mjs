// Check the physical counterexample for the second target from game 37.
// Test all first-goal routes, then all 9 potential next holes at each exit.
import {gunzipSync} from 'node:zlib'
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {replay} from '../attainable/motion.mjs'
import {forms,types,mass} from '../last_source/solver.mjs'
import {place,spawn,distance,open} from '../first_split/engine.mjs'
import {plan,afterHold,predict} from '../../deploy/physics.mjs'
const start=JSON.parse(gunzipSync(readFileSync(new URL('../exit_map/blind/37.jsonl.gz',import.meta.url)))
    .toString().split('\n')[105]).observation
const choices=['2/1/3/3','2/2/2/3','2/3/2/3']
const cols=[...'0123456789'].map(Number)
const routes=[]
const g0=start.garbage_rows,ready=start.current+start.next.join('')
assert.equal(g0,3)
assert.equal(ready,'LOSIJZ')
function keygen(o,k){
  const [p,rotation,column,y]=k.split('/').map(Number)
  const inputs=replay(o,'',[[p,rotation,column,y]],false).steps?.[0].keys
  if(!inputs)return null
  const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:y+o.garbage_rows,inputs})
  return {inputs,result:predict(o,landing)}
}
function visit(o,path,r,s){
  const g=o.garbage_rows,h=Math.log2(1023^o.rows[g-1])
  const a=o.rows.slice(g)
  while(a.at(-1)===0)a.pop()
  const i=path.length
  if(i===5)assert.deepEqual([g,h,o.current,o.hold],[5,s,'Z','O'])
  const tests=[]
  for(const p of new Set([o.current,o.hold])){
    assert(spawn(a,g,h,p))
    for(const f of forms[p]){
      const y=i?-1:3
      if(i&&f.rows[0]!==1<<h)continue
      const k=[types.indexOf(p),f.r,f.x,y].join('/')
      if(!i&&!choices.includes(k))continue
      const b=place(a,g,h,f,y)
      if(!b)continue
      const trial=keygen(o,k)
      const budget=distance(a,g,h,f,y,false)+Number(p!==o.current)
      assert.equal(!!trial,budget<=40)
      if(i===5){
        const gravity=distance(a,g,h,f,y,true)
        assert(!trial||Number.isFinite(gravity))
        tests.push({k,straight:open(a,g,f,y),keys:trial?.inputs||null,gravity:Number.isFinite(gravity)})
        continue
      }
      if(!trial)continue
      const {inputs,result:v}=trial
      const rows=v.expected.slice()
      assert.equal(v.refill,i?0:6)
      if(!i)for(let j=0;j<6;j++)rows[5-j]=1023^(1<<(j%2?s:r))
      const ac=afterHold(o,inputs[0]==='Hold')
      const obs={rows,locked:v.locked,remaining:v.remaining,garbage_rows:v.garbage_rows,
        current:ac.queue[0],hold:ac.hold,next:[...ac.queue.slice(1),types[i]]}
      assert.deepEqual(b,[rows.slice(obs.garbage_rows).filter(Boolean),obs.garbage_rows])
      visit(obs,[...path,{k,inputs}],r,s)
    }
  }
  if(i===5)routes.push({r,s,path,cap:a,mass:mass(a),g,held:o.hold,tests})
}
for(const r of cols)if(r!==6)for(const s of cols)if(s!==r)visit(start,[],r,s)
const summary=choices.map(k=>{
  const v=routes.filter(q=>q.path[0].k===k)
  const wins=pred=>[...new Set(v.filter(q=>q.tests.some(pred)).map(q=>q.r*10+q.s))]
  const first=[...new Set(v.map(q=>q.r))]
  assert.deepEqual(first,[0,4])
  return {k,first,static:wins(()=>true),straight:wins(t=>t.straight),legal:wins(t=>t.keys),gravity:wins(t=>t.gravity),
    example:v.find(q=>q.r===0&&q.s===4)}
})
assert.deepEqual(summary.map(x=>x.legal),[[4],[],[4]])
assert.deepEqual(summary.map(x=>x.gravity),[[4],[],[4]])
assert.deepEqual(summary.map(x=>x.straight),[[],[],[4]])
assert.deepEqual(summary.map(x=>x.static),[[4],[4],[4]])
writeFileSync(process.argv[2]+'/motion.json',JSON.stringify({start,summary,routes})+'\n')
console.log('Verified',routes.length,'paths through the first new hole')

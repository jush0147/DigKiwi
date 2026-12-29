// Independent forward enumeration for two selected cuts. Replay adapted from #321 case34.mjs.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
import {observation} from '../exit_map/price.mjs'
const [dir,dest]=process.argv.slice(2)
const cuts=JSON.parse(readFileSync(dest+'/covers.json'))
const traces=[],policies=new Map(),cols=[0,1,2,3,4,5,6,7,8,9],key=v=>v.join('/')
let locks=0
function simulate(initial,tag,word,r,s,h,moves){
  let o=structuredClone(initial)
  const keys=[],holes=[r,s,h,s,h,s,h,s,h,s,h,s,h,s,h,s,h,s,h,s]
  for(const [t,k]of moves.entries()){
    const move=k.split('@').at(-1).split('/').map(Number)
    const [p,rotation,column,y]=move
    const inputs=replay(o,'',[move],false).steps[0].keys
    assert(inputs.length<=40)
    const shown=initial.remaining-o.remaining+o.garbage_rows-initial.garbage_rows
    const history=[tag,t,word.slice(0,Math.min(t,initial.garbage_rows-2)),holes.slice(0,Math.min(shown,3))].join('/')
    const result=JSON.stringify([k,inputs])
    if(policies.has(history))assert.equal(policies.get(history),result)
    policies.set(history,result)
    const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+y,inputs})
    const v=predict(o,landing),a=afterHold(o,inputs[0]==='Hold')
    const rows=v.expected.slice()
    for(let j=0;j<v.refill;j++)rows[v.refill-j-1]=1023^(1<<holes[shown+j])
    o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:a.hold,
      current:a.queue[0],next:[...a.queue.slice(1),word[t]]}
    assert.equal(v.digs,Number(y===-1))
    keys.push(inputs)
    locks++
  }
  assert.equal(initial.remaining-o.remaining,initial.garbage_rows+3)
  traces.push({tag,word,r,s,h,moves,keys})
}
const memo=new Map()
function each(a,g,u,cur,h,spare,next){
  if(!spawn(a,g,h,cur))return
  for(const p of new Set([cur,u])){
    if(!spawn(a,g,h,p))continue
    for(const f of forms[p])for(let y=-1;y<=(spare?a.length:-1);y++){
      if(y<0&&f.rows[0]!==1<<h)continue
      const b=place(a,g,h,f,y)
      if(!b)continue
      const k=key([types.indexOf(p),f.r,f.x,y])
      const id=[k,g,h,...a].join('.')
      if(!memo.has(id))memo.set(id,distance(a,g,h,f,y,false))
      if(memo.get(id)+Number(p!==cur)>40)continue
      next(...b,p===cur?u:cur,k,y<0)
    }
  }
}

function one(tag,z){
  const {i,t,o,path,cut,w,pool,r,s,chosen}=z
  const raw=JSON.parse(gunzipSync(readFileSync(dir+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().split('\n')[t]).observation
  assert.deepEqual(observation(raw),o)
  const q=(o.ready+w).slice(path.length)
  const ends={},wins={}
  function next(a,g,u,q,d,p){
    if(d===2){
      const id=[g,u,q,...a].join('/')
      ends[id]??={path:p,cell:{}}
      for(const x of pool)for(const h of cols)if(h!==s){
        function dig(a,g,u,q,route){
          each(a,g,u,q[0],h,q.length>1,(b,m,v,code,dug)=>{
            const seq=route.concat(code)
            if(dug)ends[id].cell[x+h]??=seq
            else dig(b,m,v,q.slice(1),seq)
          })
        }
        dig(a,g,u,q+x,[])
      }
      return
    }
    each(a,g,u,q[0],d?s:r,q.length>2-d,(b,m,v,code,dug)=>next(b,m,v,q.slice(1),d+dug,p.concat(code)))
  }
  next(cut.a,cut.g,cut.u,q,0,[])
  const table={}
  for(const [id,{cell}]of Object.entries(ends))table[id]=[...pool].map(x=>cols.reduce((v,h)=>v|(cell[x+h]?1<<h:0),0))
  assert.deepEqual(table,z.ends)
  const all=new Set(Object.values(ends).flatMap(z=>Object.keys(z.cell)))
  for(const x of pool)for(const h of cols)if(all.has(x+h)){
    const id=chosen.find(name=>ends[name].cell[x+h])
    assert(id)
    wins[x+h]=id
    const word=w+x+pool.replace(x,'')+types+types
    simulate(raw,tag,word,r,s,h,path.concat(ends[id].path,ends[id].cell[x+h]))
  }
  // Exhaust smaller covers among unique nonempty response vectors.
  const profiles=[...new Set(Object.values(ends).map(e=>Object.keys(e.cell).sort().join(',')))].filter(Boolean)
  let trials=0
  function smaller(start,left,selected){
    if(!left){
      trials++
      assert(new Set(selected).size<all.size)
      return
    }
    for(let i=start;i<=profiles.length-left;i++)smaller(i+1,left-1,selected.concat(profiles[i].split(',')))
  }
  smaller(0,z.size-1,[])
  return {ends,wins,profiles,trials}
}
const out={}
for(const tag of ['largest','together'])if(cuts[tag])out[tag]=one(tag,cuts[tag])
out.locks=locks
out.traces=traces.length
console.log('replayed',out.traces,locks)
writeFileSync(dest+'/examples.json',JSON.stringify(out,null,1)+'\n')
writeFileSync(dest+'/keys.gz',gzipSync(traces.map(z=>JSON.stringify(z)+'\n').join('')))

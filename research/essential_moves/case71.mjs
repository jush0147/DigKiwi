// Post hoc direct construction from blind game 71. Traverse through
// seven digs by forward motion, with no value or menu solver.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {forms,types} from '../last_source/solver.mjs'
import {distance,spawn,place} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
const [src,dest]=process.argv.slice(2)
const raw=JSON.parse(gunzipSync(readFileSync(src+'/71.jsonl.gz')).toString().split('\n')[93]).observation
const h=raw.rows.slice(0,5).reverse().map(v=>Math.log2(1023^v))
assert.deepEqual(h,[2,3,5,7,3])
const known=raw.current+raw.next.join('')
assert.equal(known,'SIZOZI')
assert.equal(raw.hold,'J')
const pool='OTSJL'
const letters=[...pool].flatMap(x=>[...pool.replace(x,'')].map(y=>x+y))
const cols=[0,1,2,3,4,5,6,7,8,9]
const answers={},memo=new Map()
function walk(a,g,d,u,path,r,s,w){
  const t=path.length
  if(d===5&&w===null){
    for(const word of letters)for(const i of cols)if(i!==3)walk(a,g,d,u,path,i,s,word)
    return
  }
  if(d===6&&s===null){
    for(const j of cols)if(j!==r)walk(a,g,d,u,path,r,j,w)
    return
  }
  if(d===7){
    const moves=path.map(z=>z.k)
    for(const z of path){
      if(!memo.has(z.key))memo.set(z.key,distance(...z.args,false))
      if(memo.get(z.key)+z.hold>40)return
    }
    const id=w+r+s
    const first=answers[moves[0]]??={}
    const second=first[moves[1]]??={}
    second[id]??=moves
    return
  }
  const cur=t<6?known[t]:w[t-6],hole=d<5?h[d]:d===5?r:s
  if(!spawn(a,g,hole,cur))return
  for(const p of new Set([cur,u])){
    if(!spawn(a,g,hole,p))continue
    for(const f of forms[p])for(let y=-1;y<=(t===d?a.length:-1);y++){
      if(y<0&&f.rows[0]!==1<<hole)continue
      const b=place(a,g,hole,f,y)
      if(!b)continue
      const k=[types.indexOf(p),f.r,f.x,y].join('/')
      const z={k,key:[k,g,hole,...a].join('.'),args:[a,g,hole,f,y],hold:+(p!==cur)}
      path.push(z)
      walk(...b,d+(y<0),p===cur?u:cur,path,r,s,w)
      path.pop()
    }
  }
}
walk([576],5,0,raw.hold,[],null,null,null)
assert.deepEqual(raw.rows.slice(5).filter(Boolean),[576])
const J='5/2/0/-1',B='3/1/8/1',C='5/1/0/0',wide='3/1/1/-1',left='3/0/0/1'
const ids=v=>Object.keys(v).sort()
assert.deepEqual(ids(answers),[J,B,C,wide].sort())
const a=answers[J][left],b=answers[J][B]
assert.equal(ids(a).length,8)
assert.equal(ids(b).length,85)
assert(ids(a).every(k=>!(k in b)))
assert.deepEqual(ids(answers[J]),[left,'3/1/0/1','3/1/1/1',B].sort())
for(const k of ids(answers[J]))if(k!==B)assert.deepEqual(ids(answers[J][k]),ids(a))
assert.deepEqual(ids(answers[B]),[J])
assert.deepEqual(ids(answers[B][J]),ids(b))
assert.deepEqual(ids(answers[C]),[wide])
assert.deepEqual(ids(answers[C][wide]),ids(a))
const table=[...pool].map(x=>{
  const count=v=>ids(v).filter(k=>k[0]===x).length
  return {x,right:count(b),left:count(a)}
})
assert.deepEqual(table.map(v=>[v.right,v.left]),[[0,0],[27,2],[18,1],[20,1],[20,4]])
const union=Object.assign({},...Object.values(answers[wide]))
assert.equal(ids(union).length,10)
const switchL=Object.fromEntries(Object.entries({...a,...b}).filter(([k])=>k[0]==='L'?k in a:k in b))
assert.equal(ids(switchL).length,69)
const witness=[],publicChoices=new Map()
let locks=0
function demonstrate(tag,solutions){
  for(const [id,moves]of Object.entries(solutions)){
    const [x,y]=id,r=+id[2],s=+id[3],source=x+y+pool.replace(x,'').replace(y,'')+types
    const keys=[]
    let o=structuredClone(raw)
    for(const [t,k]of moves.entries()){
      const m=k.split('/').map(Number)
      const [p,rotation,column,dr]=m
      const info=raw.remaining-o.remaining+o.garbage_rows-5
      if(moves[0]===J&&t===1)assert.equal(info,0)
      if(t===2)assert(info>=2)
      const signal=[tag,t,source.slice(0,Math.min(t,2)),info? r:'?',info>1?s:'?'].join('/')
      const inputs=replay(o,'',[m],false).steps[0].keys
      assert(inputs.length<=40)
      const value=JSON.stringify([k,inputs])
      if(publicChoices.has(signal))assert.equal(publicChoices.get(signal),value)
      publicChoices.set(signal,value)
      const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+dr,inputs})
      const v=predict(o,landing),after=afterHold(o,inputs[0]==='Hold')
      const rows=v.expected.slice()
      for(let j=0;j<v.refill;j++)rows[v.refill-j-1]=1023^(1<<((info+j)%2?s:r))
      o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:after.hold,
          current:after.queue[0],next:[...after.queue.slice(1),source[t]]}
      keys.push(inputs)
      locks++
    }
    assert.equal(raw.remaining-o.remaining,7)
    witness.push({tag,id,keys})
  }
}
demonstrate('J-right',b)
demonstrate('J-left',a)
demonstrate('J-switch',switchL)
demonstrate('S-right',answers[B][J])
demonstrate('J-prep',answers[C][wide])
const summary={locks,replays:witness.length,table,extra:ids(a).filter(k=>k[0]==='L')}
console.log(summary)
writeFileSync(dest+'/case71.json',JSON.stringify({summary,raw,answers})+'\n')
writeFileSync(dest+'/case71.gz',gzipSync(witness.map(v=>JSON.stringify(v)+'\n').join('')))

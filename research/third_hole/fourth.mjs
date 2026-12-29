// Exploratory. Extend development #34 under the requirement T is
// reached by lock 7. All relevant signals are public by lock 6.
import {readFileSync,writeFileSync} from 'node:fs'
import {forms,types} from '../last_source/solver.mjs'
import {distance,place,spawn} from '../first_split/engine.mjs'
import assert from 'node:assert/strict'
const dir=process.argv[2]
import {replay} from '../attainable/motion.mjs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
const {initial,o,arms}=JSON.parse(readFileSync(dir+'/case34.json'))
const codes=(f,y)=>[types.indexOf(f.p),f.r,f.x,y].join('/')
const cache=new Map()
function choices(a,g,u,c,h,spare,callback){
  if(!spawn(a,g,h,c))return
  for(const p of new Set([c,u])){
    if(!spawn(a,g,h,p))continue
    for(const f of forms[p])for(let y=-1;y<=(spare?a.length:-1);y++){
      if(y<0&&f.rows[0]!==1<<h)continue
      const b=place(a,g,h,f,y)
      if(!b)continue
      const k=codes(f,y),id=[...a,g,k,h].join()
      const test=()=>{
        if(!cache.has(id))cache.set(id,distance(a,g,h,f,y,false))
        return cache.get(id)+Number(p!==c)<=40
      }
      callback(...b,p===c?u:c,k,y<0,test)
    }
  }
}
const res={}
for(const [key,arm]of Object.entries(arms))if(arm.ends.length){
  assert.equal(arm.ends.length,Object.keys(arm.S).length)
  const wins={},hits=new Set()
  for(const z of arm.ends){
    assert(z.g===4&&z.path.length===6)
    for(const x of o.last)for(let h=0;h<10;h++)if(h!==+z.pair[1]){
      choices(z.a,z.g,z.u,x,h,false,(a,g,u,k,_,ok)=>{
        if(!ok())return
        hits.add(x+z.pair+h)
        for(const y of o.last.replace(x,''))for(let j=0;j<10;j++)if(h!==j){
          const pool=o.last.replace(x,'').replace(y,'')
          const id=w=>x+y+w+z.pair+h+j
          choices(a,g,u,y,j,true,(b,m,v,p,dig,test)=>{
            if(dig){
              if(test())for(const w of pool)wins[id(w)]=[k,p]
            }else for(const w of pool){
              if(wins[id(w)])continue
              choices(b,m,v,w,j,false,(c,n,e,q,__,last)=>{
                if(last()&&test())wins[id(w)]=[k,p,q]
              })
            }
          })
        }
      })
    }
  }
  assert.deepEqual(hits,new Set(Object.keys(arm.T)))
  const now=Object.values(wins).filter(p=>p.length===2).length
  res[key]={now,spare:Object.keys(wins).length,wins}
  console.log(key,now,res[key].spare)
}
const history=new Map()
for(const [k,z]of Object.entries(res)){
  z.keys={}
  for(const [id,tail]of Object.entries(z.wins)){
    const prefix=arms[k].S[id.slice(3,5)]
    const letters=id.slice(0,3)
    const word=letters+[...o.last].filter(x=>!letters.includes(x)).join('')+types
    const holes=id.slice(3)+id.slice(5).repeat(6)
    let raw=structuredClone(initial)
    const keys=z.keys[id]=[]
    for(const [t,code]of prefix.concat(tail).entries()){
      const m=code.split('/').map(Number)
      const [p,rotation,column,y]=m
      const shown=initial.remaining-raw.remaining+raw.garbage_rows-o.g
      if(t)assert(shown>=4)
      const inputs=replay(raw,'',[m],false).steps[0].keys
      assert(inputs.length<=40)
      const info=[k,t,letters.slice(0,t),holes.slice(0,Math.min(4,shown))].join('/')
      if(history.has(info))assert.deepEqual(history.get(info),inputs)
      history.set(info,inputs)
      const v=predict(raw,plan(raw,{action:'play',piece:types[p],rotation,column,row:raw.garbage_rows+y,inputs}))
      const after=afterHold(raw,inputs[0]==='Hold'),rows=v.expected.slice()
      for(let i=0;i<v.refill;i++)rows[v.refill-i-1]=1023^(1<<Number(holes[shown+i]))
      raw={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:after.hold,
        current:after.queue[0],next:[...after.queue.slice(1),word[t]]}
      if(t===6)assert.equal(initial.remaining-raw.remaining,6)
      keys.push(inputs)
    }
    assert.equal(initial.remaining-raw.remaining,7)
  }
}
writeFileSync(dir+'/fourth.json',JSON.stringify(res,null,1)+'\n')

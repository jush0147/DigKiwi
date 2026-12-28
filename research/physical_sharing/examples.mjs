// Replay legal constructed openings. Also test unreachable targets with
// a separate forward traversal using the deployment primitives directly.
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {cells,spawn,move,plan,predict,afterHold} from '../../deploy/physics.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {place,distance} from '../first_split/engine.mjs'
import {cut} from './cut.mjs'
import rules from '../../support/guideline.json' with {type:'json'}

const form=([p,r,x])=>forms[p].find(f=>f.r===r&&f.x===x)
const board=(h,a)=>Array.from({length:20},(_,i)=>i<9?1023^(1<<((h+i%2)%10)):a[i-9]||0)
function path(rows,f,y){
  const todo=[[spawn(rows,f.p),[]]],seen=new Set()
  for(const [s,steps] of todo){
    const id=[s.r,s.x,s.y].join('/')
    if(seen.has(id))continue
    seen.add(id)
    const dest=move({rows},s,'HD')
    if(cells(dest).every(([v,u])=>f.rows[v-y]&(1<<u)))return [...steps,'HD']
    if(steps.length>=39)continue
    for(const k of ['SD','Left','Right','CW','CCW','Rot180']){
      try{todo.push([move({rows},s,k),[...steps,k]])}
      catch(e){assert.match(e.message,/blocked/)}
    }
  }
  return null
}
function probe(h,a,f){
  const buttons=path(board(h,a),f,8)
  const lower=distance(a,9,h,f,-1,false),upper=distance(a,9,h,f,-1,true)
  assert.equal(buttons?.length??Infinity,lower)
  return {cap:a,buttons,unitDescent:isFinite(upper)}
}
function opening(h,bag,route){
  assert.equal([...new Set(bag)].sort().join(''),[...types].sort().join(''))
  const stream=bag+types+types
  let o={current:bag[0],hold:null,next:[...bag.slice(1,6)],remaining:100,locked:0,
      garbage_rows:9,rows:board(h,[])}
  let pointer=6
  const trace=[]
  for(const step of route){
    const f=form(step),row=9+step[3],hold=o.current!==f.p
    const {piece,queue}=afterHold(o,hold)
    assert.equal(piece,f.p)
    const buttons=path(o.rows,f,row)
    assert(buttons)
    const inputs=hold?['Hold',...buttons]:buttons
    const d={action:'play',piece,rotation:f.r,row,column:f.x,inputs}
    const dest=plan(o,d),out=predict(o,dest)
    assert.equal(out.digs,Number(row===8))
    assert(!out.refill&&out.cleared===out.digs)
    trace.push({current:o.current,hold:o.hold,next:o.next.join(''),move:step,inputs,
                landing:cells(dest),cap:out.expected.slice(out.garbage_rows).filter(Boolean)})
    const next=queue.slice(1)
    while(next.length<5)next.push(stream[pointer++])
    o={...o,rows:out.expected,locked:o.locked+1,hold:hold?o.current:o.hold,current:queue[0],
        next,garbage_rows:out.garbage_rows,remaining:out.remaining}
  }
  return {h,bag,trace}
}
const goal=['S',1,3,-1],target=form(goal)
const kick=opening(4,'STIOJLZ',[['T',2,4,0],['I',0,5,2],goal])
const a=kick.trace[0].cap,b=kick.trace[1].cap
const C=cut(a,9,4,target)
assert.equal(C.test(b),1)
kick.before=probe(4,a,target)
assert(!kick.before.buttons&&!kick.before.unitDescent)
kick.options=[]
for(const piece of 'IS')for(const f of forms[piece])for(let y=-1;y<=a.length;y++){
  if(y===-1&&f.rows[0]!==16)continue
  const next=place(a,9,4,f,y)
  if(!next)continue
  const keys=path(board(4,a),f,9+y)
  if(!keys)continue
  assert(y>=0)
  const [cap,g]=next
  assert.equal(g,9)
  const digs=[]
  for(const p of piece==='I'?'OS':'OI')for(const z of forms[p]){
    if(z.rows[0]!==16||!place(cap,9,4,z,-1))continue
    digs.push({target:[p,z.r,z.x],...probe(4,cap,z)})
  }
  kick.options.push({move:[piece,f.r,f.x,y],keys,digs})
}
assert.equal(kick.options.filter(v=>v.move[0]==='I').length,19)
assert.deepEqual(kick.options.filter(v=>v.digs.some(t=>t.unitDescent)).map(v=>v.move),[['I',0,5,2]])
assert.deepEqual(kick.trace[2].inputs,['Hold','SD','CCW','HD'])
const test=a=>{
  const rows=board(4,a)
  const s=move({rows},spawn(rows,'S'),'SD')
  return rules.minos.S.kicks['<3'].map(([dy,dx])=>{
    const pts=cells({...s,r:3,x:s.x+dx,y:s.y+dy}).map(([r,x])=>[r-9,x])
    return {dy,dx,pts,blocked:pts.filter(([r,x])=>rows[r+9]>>x&1)}
  })
}
kick.tests=[test(a),test(b)]
assert.deepEqual(kick.tests.map(l=>l.findIndex(v=>!v.blocked.length)),[2,3])

// Adding O blocks access to the turn source, even though adding I can
// change which kick would be taken from that source.
const blocked=opening(1,'LTOIJSZ',[['T',2,3,0],['O',0,2,2],['I',1,0,0]])
const l=form(['L',2,1])
const d=blocked.trace[1].cap,e=blocked.trace[2].cap
blocked.before=probe(1,d,l)
blocked.after=probe(1,e,l)
blocked.code=cut(d,9,1,l).test(e)
assert(blocked.code===1&&!blocked.before.buttons&&!blocked.after.unitDescent)
const control=opening(1,'LTIOJSZ',[['T',2,3,0],['I',1,0,0],['L',2,1,-1]])

// A stopping surface instead of a different kick. The old upper model
// allowing arbitrary unit descent already has a path without the J.
const stop=opening(5,'ZILOSJT',[['Z',1,7,0],['I',0,6,3],['L',3,5,4],
  ['O',0,3,0],['S',0,3,6],['J',0,0,0],['T',1,5,-1]])
const t=form(['T',1,5]),u=stop.trace[4].cap,v=stop.trace[5].cap
stop.before=probe(5,u,t)
stop.code=cut(u,9,5,t).test(v)
assert(stop.code===2&&!stop.before.buttons&&stop.before.unitDescent)

const data=JSON.stringify({kick,blocked,control,stop},null,2)+'\n'
if(process.argv[2]==='--save')writeFileSync(process.argv[3],data,{flag:'wx'})
else assert(data===readFileSync(new URL('evidence/examples.json',import.meta.url),'utf8').replaceAll('\r\n','\n'))
console.log('Replayed',kick.options.length,'options and four openings')
for(const v of [kick,blocked,control,stop])console.log(v.bag,v.trace.map(t=>t.inputs.join(' ')))

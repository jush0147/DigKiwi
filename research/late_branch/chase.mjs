// Constructive witnesses on the same tape. No route choice here is a policy.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {replay} from '../attainable/motion.mjs'
import {afterHold,plan,predict} from '../../deploy/physics.mjs'
const types='IOTSZJL'
function test(path,rows,start,s){
  let o=rows[start].observation
  const count=o.remaining
  const holes=new Map()
  for(const {observation:a} of rows.slice(start)){
    for(let i=0;i<a.garbage_rows;i++)holes.set(count-a.remaining+i,a.rows[a.garbage_rows-1-i])
  }
  const keys=[],digs=[]
  for(const [i,m] of path.entries()){
    const w=rows[start+i].observation
    assert(w.current===o.current&&w.next.join('')===o.next.join(''))
    const piece=types[m[0]]
    const v=replay(o,'',[m],false)
    if(!v.steps)return null
    const input=v.steps[0].keys
    if(input.length>40)return null
    const b=predict(o,plan(o,{action:'play',piece,column:m[2],rotation:m[1],row:o.garbage_rows+m[3],inputs:input}))
    if(b.digs)digs.push(i+1)
    keys.push(input)
    if(i+1===path.length)break
    const u=rows[start+i+1].observation
    const full=b.expected.map((r,j)=>r??holes.get(count-b.remaining+b.garbage_rows-1-j))
    assert(full.every(r=>Number.isInteger(r)))
    o={current:u.current,next:u.next,hold:afterHold(o,input[0]==='Hold').hold,rows:full,
       locked:b.locked,remaining:b.remaining,garbage_rows:b.garbage_rows}
  }
  assert(digs.length===s.k+1&&digs[s.k-1]<=6&&digs[s.k]<=s.W8)
  return {digs,keys}
}
const out=[]
for(const line of readFileSync(process.argv[2],'utf8').trim().split('\n')){
  const {groups,...s}=JSON.parse(line)
  const rows=gunzipSync(readFileSync('blind/'+String(s.game).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  rows.pop()
  const fixed=JSON.parse(gunzipSync(readFileSync('blind/'+String(s.game).padStart(2,'0')+'.json.gz'))).first.route
  const same=path=>JSON.stringify(path.slice(0,fixed.length))===JSON.stringify(fixed)
  let witness=null,preserved=false
  // Prefer keeping the entire intervention, then short witnesses, then solver order.
  const choices=groups.flatMap(([p,q])=>p.flatMap(a=>q.map(b=>[...a,...b])))
  choices.sort((a,b)=>Number(same(b))-Number(same(a))||a.length-b.length)
  for(const path of choices){
    try{witness=test(path,rows,s.t,s)}
    catch(e){
      assert.match(e.message,/obstructed spawn|unobservable lock|would cross deadline/)
    }
    if(witness){preserved=same(path);break}
  }
  const exact=preserved?'kept':!choices.some(same)&&!s.unclear_fixed?'excluded':'open'
  out.push({...s,exact,outcome:witness?'match':!choices.length&&!s.unresolved?'excluded':'open',witness})
}
console.log(JSON.stringify(out,null,2))

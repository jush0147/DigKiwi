// Diagnose every opening tie made unsafe by the #329 two-row rule.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {prepare} from '../physical_sharing/reverse.mjs'
import {compile} from '../last_dig/cut.mjs'
import {context,weight} from './choose.mjs'
prepare()
const dir=process.argv[2]
const data=gunzipSync(readFileSync(dir+'/values.gz')).toString().trim().split('\n').map(JSON.parse)
const {delayed_tie_risk}=JSON.parse(readFileSync(dir+'/checked.json'))
const [v]=delayed_tie_risk
assert.equal(delayed_tie_risk.length,1)
const {i,t}=v,{o,full,wide}=data.find(z=>z.i===i&&z.t===t)
const rep=compile(o),ctx=context(o,rep,{})
const c=rep.tree.children.find(k=>k.move===full.move)
assert.deepEqual([o.g,c.g,c.d,c.t],[3,9,0,1])
// After this opening all X,R,S,T are public. An early user can
// condition move 2 on the entire world. Withholding X,T forces
// one common second move per R,S. That move must dig.
const groups={}
for(const a of c.children){
  assert.equal(a.d,1)
  const wins=new Map()
  ctx.union(a,wins)
  for(const [j,mask]of wins)for(let h=0;h<10;h++)if(mask>>h&1){
    const key=String(j%100).padStart(2,'0'),cell=o.last[Math.floor(j/100)]+h
    const g=groups[key]??={moves:{},mass:{}}
    g.mass[cell]=weight(10*j+h)
    ;(g.moves[a.move]??=[]).push(cell)
  }
}
let withSignals=0,delayed=0
const lost={}
for(const [key,g]of Object.entries(groups)){
  const all=Object.values(g.mass).reduce((a,b)=>a+b,0)
  const restricted=Math.max(...Object.values(g.moves).map(xs=>xs.reduce((v,x)=>v+g.mass[x],0)))
  if(all>restricted)lost[key]={...g,all,restricted}
  withSignals+=all
  delayed+=restricted
}
assert.equal(withSignals,v.moves[full.move][8])
assert.equal(delayed,v.moves[full.move][4])
console.log(i,t,withSignals,delayed,Object.keys(lost).length)
writeFileSync(dir+'/tie.json',JSON.stringify({i,t,o,wide,withSignals,delayed,lost},null,1)+'\n')

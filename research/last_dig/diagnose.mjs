import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {types,forms} from '../last_source/solver.mjs'
import {place,open} from '../first_split/engine.mjs'
import {compile} from './cut.mjs'
import {evaluate} from './price.mjs'
import assert from 'node:assert/strict'
const [dir,dest]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const data=read('queries')
let checks=0,gain=0,loss=0,openNew=0,high=0
const examples={}
const rows=[]
for(const {o,i,t}of data){
 const tree=compile(o)
 if(!tree.tree)continue
 function observe(s,u,c,x,m,imm,direct){
  checks++
  const {a,g}=s,b=imm|direct
  assert(g===3)
  let cleared=0,openMask=0
  for(const f of forms[types[x]])if(!(f.rows[0]&(f.rows[0]-1))&&open(a,g,f,-1))openMask|=f.rows[0]
  if(openMask&~imm)openNew++
  if(a.length<=5)assert.equal((openMask&~m),0)
  else high++
  const extra=m&~b,missing=b&~m
  if(!extra&&!missing)return
  gain+=Number(!!extra)
  loss+=Number(!!missing)
  const row={i,t,a,u:types[u],c:types[c],x:types[x],imm,direct,m,extra,missing,op:openMask}
  rows.push(row)
  if(missing)examples.loss??=row
  if(extra)examples.gain??=row
 }
 evaluate(o,tree,{observe})
}
console.log({checks,gain,loss,openNew,high,examples})
writeFileSync(dest,JSON.stringify(rows)+'\n')

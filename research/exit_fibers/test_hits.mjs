import {readFileSync}from 'node:fs'
import {samples}from './source.mjs'
import {tree,score,kernel,adaptive}from './menu.mjs'
import {enumerate}from './worlds.mjs'
import {types}from '../last_source/solver.mjs'
const stored=new Map()
for(const row of readFileSync(process.argv[2],'utf8').trim().split('\n')){
  const [key,digits,k]=row.split(' ')
  const [name,i,t,p,r,x,y,w]=key.split('/')
  const id=[name,i,t].join()
  if(!stored.has(id))stored.set(id,[...samples(Number(i),'../'+name+'/blind')].find(v=>v.locked===Number(t)))
  const o=stored.get(id)
  const H=[...digits.padStart(5,'0')].map(Number)
  const R=H.pop()
  const first=types.indexOf(p)*4096+512*r+32*x+Number(y)+1
  const obs={...o,rows:[...H.slice().reverse().map(h=>1023^(1<<h)),...o.rows.slice(4)]}
  const data=enumerate(obs)
  const root=tree(data.items)
  const branch=root.next.get(first)?.get(w+R)
  if(!branch?.menu)continue
  const v=adaptive(kernel(branch.menu))
  if(v.scores.length>=5){
    const {values,head}=score(root)
    console.log(JSON.stringify({key,digits,first,k,v,values,heads:head.map(([a,b])=>[a,b.k4,b.k5,b.full]),n:data.items.length}))
  }
}

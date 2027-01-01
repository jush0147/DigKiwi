import {samples}from './source.mjs'
import {enumerate}from './worlds.mjs'
import {kernel,adaptive,score,tree,columns}from './menu.mjs'
import {weight}from '../hidden_price/routes.mjs'
const [name,ii,tt,replace]=process.argv.slice(2)
const o=[...samples(Number(ii),'../'+name+'/blind')].find(v=>v.locked===Number(tt))
if(replace){
  const h=[...replace].map(Number)
  if(h.length!==o.garbage_rows)throw Error('wrong initial height')
  o.rows.splice(0,h.length,...h.reverse().map(col=>1023^(1<<col)))
}
const z=enumerate(o,true)
const root=tree(z.items)
const {values,head,edges}=score(root)
function show(node,stem=[],ids=[]){
  if(node.menu){
    const k=kernel(node.menu),ad=adaptive(k)
    if(ad.scores.length>1){
      const cells=[]
      for(let m=1;m<1024;m++)if((m&k.active)===m&&k.val[m]===columns.reduce((s,x)=>s+(m&x?k.val[x]:0),0))cells.push(m)
      ends.push({stem,ids,scores:ad.scores,cut:ad.cut,active:k.active,
        maximal:cells.filter(m=>!cells.some(x=>m!==x&&(x&m)===m)),
        options:Object.fromEntries([...node.menu].map(([a,ds])=>[a,Object.fromEntries([...ds].map(([w,opts])=>[w,[...opts]]))]))})
    }
  }else for(const [x,bs]of node.next)for(const [id,n]of bs)show(n,[...stem,x],[...ids,id])
}
const ends=[]
show(root)
console.log(JSON.stringify({name,i:+ii,o,unit:z.bag.length*(18-weight(z.last))*272,values,head,edges,ends,items:z.items,bag:z.bag}))

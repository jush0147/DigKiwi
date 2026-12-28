// Counterfactual construction only. After three public digs the next
// three letters can be any ordered triple from a fresh bag.
import {readFileSync,writeFileSync} from 'node:fs'
import {compile} from './compile.mjs'
import {families} from './families.mjs'
import {types} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {words} from '../after_success/solve.mjs'
const folder=process.argv[2]
const {six}=JSON.parse(readFileSync(folder+'/examples.json'))
const options=words({last:types,g:6})
const records=[],largest={}
for(const w of options){
 const o={...six.public,ready:six.public.ready.slice(0,3)+w,last:[...types].filter(p=>!w.includes(p)).join('')}
 const rep=compile(o)
 let best=0
 for(let r=0;r<10;r++){
   if(r===7||!rep.tree)continue
   const menus=families({...rep.tree,move:'root'},r)
   if(menus.length<2)continue
   const u=menus.reduce((m,x)=>m|x.m,0)
   const ok=m=>menus.some(z=>(m&~z.m)===0)
   for(let m=u;m;m=(m-1)&u){
     const n=count[m]
     if(n<=best||n>menus.length||ok(m))continue
     let minimal=true
     for(let v=m;v;v&=v-1)if(!ok(m^(v&-v))){minimal=false;break}
     if(minimal){
       best=n
       largest[n]??={w,r,m,menus}
     }
   }
 }
 records.push([w,best])
}
const histogram={}
for(const [,n]of records)histogram[n]=(histogram[n]||0)+1
console.log(histogram)
writeFileSync(folder+'/triple.json',JSON.stringify({records,largest,histogram})+'\n')

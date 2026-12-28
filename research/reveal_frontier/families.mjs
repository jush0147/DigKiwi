import {compile} from './compile.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {count} from '../one_more_dig/matrix.mjs'
import assert from 'node:assert/strict'
export function families(node,i){
  const options=[]
  function go(n,path){
    const m=n.mask[i]&1023
    if(!m)return
    if(n.seen===2){
      if(!options.some(v=>(m&~v.m)===0))options.push({m,path})
    }else for(const c of n.children)go(c,[...path,c.move])
  }
  go(node,[node.move])
  return options.filter(v=>!options.some(z=>z.m!==v.m&&(v.m&~z.m)===0))
}
function missing(sets){
  const u=sets.reduce((m,x)=>m|x.m,0)
  const ok=m=>sets.some(z=>(m&~z.m)===0)
  const a=[]
  for(let m=u;m;m=(m-1)&u){
    if(ok(m))continue
    let minimal=true
    for(let v=m;v;v&=v-1)if(!ok(m^(v&-v))){minimal=false;break}
    if(minimal)a.push(m)
  }
  return a
}
export function analyze(file){
 const counts={},cases=[]
 for(const z of gunzipSync(readFileSync(file+'/queries.gz')).toString().trim().split('\n').map(JSON.parse)){
   const keys=Object.keys(z.menu).filter(k=>z.menu[k].legal[2]<z.menu[k].upper)
   if(!keys.length)continue
   const rep=compile(z.o,new Set(keys))
   for(const n of rep.tree.children)for(const [i,m]of n.mask.entries()){
     if(count[m&1023]<3||n.seen===2)continue
     const a=families(n,i)
     if(a.length<2)continue
     const bad=missing(a),size=Math.max(...bad.map(x=>count[x]))
     assert(size>=2)
     counts[size]=(counts[size]||0)+1
     if(size>=3)cases.push({i:z.i,t:z.t,k:n.move,o:z.o,word:rep.W[Math.floor(i/10)],r:i%10,a,bad,size})
   }
 }
 cases.sort((x,y)=>y.size-x.size||x.word.length-y.word.length)
 return {counts,cases}
}

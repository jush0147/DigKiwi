// Exploratory follow-up. Union when choosing an action, Minkowski sum
// across histories the player can distinguish. No scalar reward required.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {compile} from './compile.mjs'
import {reduce} from './loss.mjs'
const [src,out]=process.argv.slice(2)
const obs=gunzipSync(readFileSync(src+'/queries.gz')).toString().trim().split('\n').map(JSON.parse)
function frontier(a){
  let last=-1
  return a.sort(([r,s],[x,y])=>x-r||y-s).filter(([,s])=>{
    if(last>=s)return false
    last=s
    return true
  })
}
const plus=(a,b)=>frontier(a.flatMap(([r,s])=>b.map(([x,y])=>[r+x,s+y])))
function solve(rep,node,log){
  const blocks=new Map()
  function label(n,id){
    const j=Math.floor(id/100),r=Math.floor(id%100/10),s=id%10
    return rep.W[j].slice(0,n.t)+'/'+(n.seen?r:'')+(n.seen===2?s:'')
  }
  function project(p,par,path){
    const own=new Map()
    if(!p.children){
      for(const [i,bits]of p.mask.entries())if(bits)
        for(let s=0;s<10;s++)if(s!==i%10)own.set(i*10+s,[[1,bits>>s&1]])
    }else{
      for(const c of p.children){
        for(const [id,pairs]of project(c,p,[...path,c.move])){
          const old=own.get(id)||[]
          own.set(id,frontier([...old,...pairs]))
        }
      }
    }
    const groups=new Map()
    for(const [id,pairs]of own){
      const ix=typeof id==='string'?blocks.get(id):id
      const key=label(par,ix)
      // A label determines the public signals. A representative world
      // can be projected back only to strictly coarser or equal labels.
      if(!blocks.has(key))blocks.set(key,ix)
      const cur=groups.get(key)
      groups.set(key,cur?plus(cur,pairs):pairs)
    }
    if(log&&par.t<=2)log.push({path,blocks:Object.fromEntries(groups)})
    return groups
  }
  return project(node,rep.tree,[node.move]).get('/')
}

const trade=[],curves=[]
for(const {i,t,o,menu,wide,unit}of obs){
  const keys=Object.keys(menu)
  if(!keys.length)continue
  const example=i===119&&t===91
  const selected=keys.filter(k=>example||menu[k].legal[1]<menu[k].legal[2])
  const arms=Object.fromEntries(keys.map(k=>[k,[menu[k].legal.slice(0,2)]]))
  if(selected.length){
    const rep=compile(o,new Set(selected))
    const log=example?[]:null
    for(const node of rep.tree.children){
      const k=node.move
      const v=solve(rep,node,log)
      assert.deepEqual([...v[0],v.at(-1)[1]],menu[k].legal)
      arms[k]=v
      if(v.length>1)trade.push({i,t,k,unit,v})
    }
    if(example){
      const loss=[]
      reduce(rep,'legal',loss)
      writeFileSync(out+'/119.json',JSON.stringify({o,wide,menu,unit,arms,log,loss},null,1)+'\n')
    }
  }
  const f=frontier(Object.values(arms).flat())
  if(f.length>1){
    const choices=f.map(([x,y])=>keys.filter(k=>arms[k].some(([r,s])=>r===x&&s===y)))
    const switchRequired=!choices[0].some(k=>choices.at(-1).includes(k))
    curves.push({i,t,unit,wide,f,choices,switchRequired})
  }
}
console.log(trade.length,curves.length,curves.filter(z=>z.switchRequired).length)
writeFileSync(out+'/trade.json',JSON.stringify({trade,curves},null,1)+'\n')

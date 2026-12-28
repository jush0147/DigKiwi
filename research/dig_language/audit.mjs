// Separate forward relaxation of every option in the full menu.
// Hand-drawn shapes, extra headroom, unit gravity and all sky poses.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {access,drawings} from '../last_source/geometry.mjs'
import {types} from '../last_source/solver.mjs'

const {fork}=JSON.parse(readFileSync(new URL('evidence/twins.json',import.meta.url),'utf8'))
const start=[63,19,16,16,16,48]
assert.deepEqual(start,fork.witnesses[0].steps[3].cap)
const H=[8,6,2,8,9,5]
const memo=new Map()
let tested=0
function reach(a,h,p,y,f){
  const key=[h,p,y,f.join('.'),...a].join('/')
  if(!memo.has(key))memo.set(key,access(a,h,p,y,f))
  return memo.get(key)
}
function* moves(a,d,free,hold,cur){
  const h=H[d],floor=1023^(1<<h)
  for(const p of new Set([cur,hold]))for(const f of drawings[p]){
    options:for(let y=-1;y<=(free?a.length:-1);y++){
      if(y<0&&f[0]!==1<<h)continue
      let support=y===-1
      const b=a.slice()
      for(let k=y<0?1:0;k<f.length;k++){
        const r=y+k
        if(a[r]&f[k])continue options
        if((r?a[r-1]:floor)&f[k])support=true
        b[r]|=f[k]
      }
      if(support)yield {p,f,y,b:b.filter(m=>m!==1023),held:cur===p?hold:cur}
    }
  }
}
function query(word){
  function possible(a,d,held,i){
    tested++
    if(d===6)return true
    for(const m of moves(a,d,i===d,held,word[i])){
      const {p,f,y,b}=m
      if(possible(b,d+Number(y<0),m.held,i+1)&&reach(a,H[d],p,y,f))return true
    }
    return false
  }
  const viable=[]
  for(const m of moves(start,0,true,'Z','T')){
    const {p,f,y,b}=m
    if(possible(b,Number(y<0),m.held,1)&&reach(start,H[0],p,y,f))
      viable.push([p,y,...f].join('/'))
  }
  return viable
}

const data=fork.pair.hidden.map(prefix=>{
  const words=[...types].filter(p=>!prefix.includes(p)).map(p=>'T'+prefix+p)
  const [a,b]=words.map(query)
  const common=a.filter(t=>b.includes(t))
  assert.deepEqual(common,['T/-1/256/896'])
  assert(a.includes('Z/5/192/96')&&!b.includes('Z/5/192/96'))
  assert(!a.includes('Z/5/8/24/16')&&b.includes('Z/5/8/24/16'))
  return {words,a,b,common}
})
const raw=JSON.stringify({tested,checks:memo.size,data})+'\n'
if(process.argv[2]==='--save')writeFileSync(process.argv[3],raw,{flag:'wx'})
else assert(raw===readFileSync(new URL('evidence/upper.json',import.meta.url),'utf8').replaceAll('\r\n','\n'))
console.log('Full relaxed menus',data.length,'paired prefixes',tested,'visits',memo.size,'motion checks')

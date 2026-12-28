import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import {compile} from '../reveal_frontier/compile.mjs'
import {reduce} from '../reveal_frontier/loss.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {select} from './fast.mjs'
import {solve,project} from './essential.mjs'

function witness(n,q,W){
  if(!n.children)return q.every(id=>{
    const x=Math.floor(id/2),v=n.mask[Math.floor(x/10)]
    return !!(id%2?v>>x%10&1:v&1024)
  })
  const blocks=new Map()
  for(const id of q){
    const x=Math.floor(id/2)
    const key=W[Math.floor(x/100)].slice(0,n.t)+'/'+String(x%100).padStart(2,'0').slice(0,n.seen)
    if(!blocks.has(key))blocks.set(key,[])
    blocks.get(key).push(id)
  }
  for(const a of blocks.values())if(!n.children.some(c=>witness(c,a,W)))return false
  return true
}
const [src,dest,mode]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(f)).toString().trim().split('\n').map(JSON.parse)
const data=read(src+'/queries.gz')
const stamps=[],rows=[],extra=[]
const signature=r=>r.constraints.map(c=>c.arms.join('/')).sort()
prepare()
for(const z of data){
  if(!Object.keys(z.menu).length)continue
  const rep=compile(z.o)
  const {output}=reduce(rep)
  const row={i:z.i,t:z.t}
  const us=[z.i,z.t]
  for(const kind of ['both','S']){
    const a=performance.now()
    const r=select(rep,output,kind)
    us.push(Math.round((performance.now()-a)*1000))
    row[kind]=r
    const {keys,constraints,menu}=r
    assert.deepEqual([...keys].sort(),Object.keys(z.menu).filter(k=>kind==='both'||z.menu[k].upper).sort())
    for(const c of constraints){
      assert(c.arms.some(j=>menu.includes(j)))
      const pass=keys.map((k,j)=>j).filter(j=>witness(rep.tree.children.find(n=>n.move===keys[j]),c.q,rep.W))
      assert.deepEqual(pass,c.arms)
    }
    const best=arms=>arms.reduce((a,j)=>Math.max(a,z.menu[keys[j]].legal[2]),0)
    assert.equal(best(keys.map((_,j)=>j)),best(menu))
    if(mode==='audit'&&keys.length>=2){
      const full=solve(project(rep,kind))
      assert.deepEqual(signature(full),signature(r))
      assert.equal(full.menu.length,menu.length)
      for(const c of full.constraints){
        const pass=keys.map((k,j)=>j).filter(j=>witness(rep.tree.children.find(n=>n.move===keys[j]),c.q,rep.W))
        assert.deepEqual(pass,c.arms)
        const orig=constraints.find(p=>String(p.arms)===String(c.arms))
        if(c.arms.length===1)assert.equal(c.q.length>1,orig.q.length>1)
      }
      extra.push({i:z.i,t:z.t,kind,...full})
    }
  }
  rows.push(row)
  stamps.push(us)
}
function save(file,arr){writeFileSync(dest+'/'+file,gzipSync(arr.map(v=>JSON.stringify(v)+'\n').join('')))}
save('menus.gz',rows)
writeFileSync(dest+'/selection.json',JSON.stringify(stamps)+'\n')
if(mode==='audit')save('full.gz',extra)
console.log('menus',rows.length,'full comparisons',extra.length)

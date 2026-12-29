// Extend the #314/#319 six-column construction by one more hole.
import {readFileSync,writeFileSync} from 'node:fs'
import {compile} from './cut.mjs'
import {evaluate} from './price.mjs'
import {observation} from '../exit_map/price.mjs'
import {types} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'
const dir=process.argv[2]
const {initial,r}=JSON.parse(readFileSync(new URL('../reveal_frontier/dev/examples.json',import.meta.url))).six
const o=observation(initial),rep=compile(o),rows=[]
function walk(n,path,atS,atT){
  const shown=n.g+n.d-o.g
  if(shown>=2)atS??=path.length
  if(shown>=3)atT??=path.length
  if(!n.children){
    assert(atT&&atS)
    n.tag={path,atS,atT}
  }else for(const c of n.children)walk(c,path.concat(c.move),atS,atT)
}
walk(rep.tree,[])
function leaf(n,table){
  const hits={}
  for(const [j,m]of table){
    if(Math.floor(j/10)%10!==r)continue
    const s=j%10,x=o.last[Math.floor(j/100)]
    ;(hits[s]??={})[x]=m
  }
  rows.push({...n.tag,a:n.a,g:n.g,u:n.u,hits})
}
evaluate(o,rep,{leaf})
assert.equal(rows.length,482)
assert.equal(new Set(rows.map(z=>[z.path.length,z.u,z.g,...z.a].join('/'))).size,482)
assert.equal(rows.filter(z=>Object.keys(z.hits).length).length,205)
assert.equal(rows.reduce((a,z)=>a+Object.keys(z.hits).length,0),527)
console.log(o,rows.length)
writeFileSync(dir+'/bridge.json',JSON.stringify({o,r,rows})+'\n')

// Split the benefit of waiting for the first new hole vs. first
// new preview when both are shown after a single dig at height 3.
// All later moves get both signals. Condition the actual world sets.
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {prepare} from '../physical_sharing/reverse.mjs'
import {compile} from '../reveal_frontier/compile.mjs'
import {evaluate} from './value.mjs'
const dir=process.argv[2]
const data=gunzipSync(readFileSync(dir+'/queries.gz')).toString().trim().split('\n').map(JSON.parse)
const trades=JSON.parse(readFileSync(dir+'/trade.json')),out=[]
prepare()
for(const {i,t,g,commit,constrained,unit}of trades)if(g===3&&commit){
  const {move,fixed}=commit
  const {o}=data.find(z=>z.i===i&&z.t===t)
  const rep=compile(o,new Set([move]))
  assert.deepEqual(rep.W,[''])
  const a=rep.tree.children[0]
  const keys=Object.keys(fixed)
  function filter(node,r){
    return {...node,mask:node.mask.map((v,j)=>j===r?v:0),children:node.children?.map(c=>filter(c,r))}
  }
  const cells={}
  for(let r=0;r<10;r++)if(r!==+o.h.at(-1)){
    for(const x of o.last)cells[x+r]={}
    for(const c of a.children)if(c.mask[r]&1023){
      const child=filter({...a,children:[c]},r)
      const cut={...rep,tree:{...rep.tree,children:[child]}}
      for(const x of o.last){
        const {output}=evaluate({...o,last:x},cut)
        cells[x+r][c.move]=output[move].free
      }
    }
  }
  function group(f){
    const b={}
    for(const [id,row]of Object.entries(cells)){
      const z=b[f(id)]??=Object.fromEntries(keys.map(k=>[k,0]))
      for(const [m,n]of Object.entries(row))z[m]+=n
    }
    return b
  }
  function price(f){return Object.values(group(f)).reduce((n,row)=>n+Math.max(...Object.values(row)),0)}
  assert.deepEqual(group(()=>0)[0],fixed)
  const scores={none:price(()=>0),letter:price(id=>id[0]),hole:price(id=>id[1]),both:price(id=>id)}
  assert.equal(scores.both,constrained[0])
  console.log(i,t,unit,scores)
  out.push({i,t,unit,move,scores,cells})
}
assert.equal(out.length,4)
writeFileSync(dir+'/signals.json',JSON.stringify(out,null,1)+'\n')

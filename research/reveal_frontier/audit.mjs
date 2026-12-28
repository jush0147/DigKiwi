// Audit all positive menus using #313's original, separate move tree,
// including all of its independent per-world choices after the old digs.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {compile} from './compile.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'

const path=new URL('../after_success/solve.mjs',import.meta.url)
const source=readFileSync(path,'utf8')
// #313 preselected first-goal saturation. Relax only that assertion.
// Resolve the same relative module imports for the in-memory copy.
assert.equal(source.split('first===reachable.size').length,2)
const adapted=source.replace('first===reachable.size','first<=reachable.size')
  .replace(/from '(\.\..*?)'/g,(_,s)=>"from '"+new URL(s,path).href+"'")
const {explore}=await import('data:text/javascript;base64,'+Buffer.from(adapted).toString('base64'))
const src=process.argv[2]
const data=gunzipSync(readFileSync(src+'/queries.gz')).toString().trim().split('\n').map(JSON.parse)
prepare()
let n=0,positions=0
for(const {i,t,o,menu,unit}of data){
  const keys=Object.keys(menu)
  if(!keys.length)continue
  const {table,unit:denom}=explore(o,keys)
  assert.equal(denom,unit)
  const rep=compile(o,new Set(keys))
  for(const node of rep.tree.children){
    const k=node.move,v=menu[k],q=table[k]
    assert.deepEqual([q.first,q.keep,q.free,q.upper],[...v.legal,v.upper],[i,t,k].join(','))
    assert.equal(q.endsets.size*9,v.firstUpper)
    for(const [j,mask]of node.mask.entries()){
      const id=j*10
      assert.equal(mask>>10,+q.endsets.has(id))
      for(let s=0;s<10;s++)assert.equal(mask>>s&1,+q.second.has(id+s))
    }
    n++
  }
  assert.equal(rep.tree.children.length,keys.length)
  positions++
}
console.log('checked',positions,'positions',n,'first moves')

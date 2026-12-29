// Post hoc. A positive certificate for identical short opportunities.
// Equality of physical unions is used only for jointly saturated arms.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {prepare} from '../physical_sharing/reverse.mjs'
import {compile} from '../reveal_frontier/compile.mjs'
const dir=process.argv[2]
const read=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const data=read('queries'),v=read('values'),out=[]
prepare()
for(const row of v){
  const {i,t,output,best}=row
  const z=data.find(q=>q.i===i&&q.t===t)
  const saturated=Object.keys(output).filter(k=>{
    const m=z.menu[k]
    return m.legal[0]===m.firstUpper&&m.legal[1]===m.upper
  })
  if(saturated.length<2)continue
  const tree=compile(z.o,new Set(saturated)).tree
  const classes=new Map()
  for(const a of tree.children)if(saturated.includes(a.move)){
    const key=a.mask.join()
    if(!classes.has(key))classes.set(key,[])
    classes.get(key).push([a.move,output[a.move].free])
  }
  const groups=[...classes.values()].filter(g=>g.length>=2)
  if(!groups.length)continue
  const split=groups.filter(g=>new Set(g.map(x=>x[1])).size>1)
  const crosses=split.filter(g=>g.some(x=>x[1]===best))
  const covers=row.top.every(k=>crosses.some(g=>g.some(([m])=>m===k)))
  if(covers)assert(row.unforced)
  out.push({i,t,groups,different:!!split.length,crosses:!!crosses.length,covers})
}
console.log('equal, different, crosses, covers',out.length,...['different','crosses','covers'].map(k=>out.filter(r=>r[k]).length))
writeFileSync(dir+'/equiv.json',JSON.stringify(out)+'\n')

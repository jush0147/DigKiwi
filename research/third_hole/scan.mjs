import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {compile} from '../reveal_frontier/compile.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {evaluate} from './value.mjs'

const [dir,dest]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const queries=read('queries'),menus=read('menus')
const data=[],times=[]
prepare()
for(const {i,t,both,S}of menus){
  // A strict ranking change at T requires at least two S candidates.
  if(S.keys.length<2)continue
  const z=queries.find(v=>v.i===i&&v.t===t)
  const rep=compile(z.o)
  const start=performance.now(),v=evaluate(z.o,rep)
  times.push([i,t,Math.round(1000*(performance.now()-start))])
  const {output,unit}=v
  assert.deepEqual(S.keys,Object.keys(output))
  for(const k of S.keys)assert.equal(output[k].prior*z.unit,z.menu[k].legal[2]*unit)
  const max=f=>Math.max(...S.keys.map(k=>f(output[k])))
  const short=max(x=>x.prior),best=max(x=>x.free)
  const top=S.keys.filter(k=>output[k].free===best)
  const tied=S.keys.filter(k=>output[k].prior===short)
  const score=k=>output[k]?.free||0
  const support=m=>m.constraints.some(c=>c.arms.every(j=>top.includes(m.keys[j])))
  const forcing=best>0&&support(both)
  const forcedS=best>0&&support(S)
  if(forcedS)assert(forcing)
  const strict={}
  for(const k of top)if(best>0){
    const a=rep.tree.children.find(v=>v.move===k)
    const larger=rep.tree.children.filter(b=>{
      const p=z.menu[b.move]
      return !top.includes(b.move)&&p.legal[0]===p.firstUpper&&p.legal[1]===p.upper&&
        a.mask.every((m,j)=>!(m&~b.mask[j]))&&b.mask.some((m,j)=>m!==a.mask[j])
    })
    if(larger.length)strict[k]=larger.map(n=>n.move)
  }
  const kept=Math.max(...both.menu.map(j=>score(both.keys[j])))
  const row={i,t,...v,short,best,top,tied,kept,wide:score(z.wide),
    flip:top.every(k=>!tied.includes(k)),priorCost:Math.max(...tied.map(k=>output[k].keep))<best,
    unforced:best>0&&!forcing,unforcedS:best>0&&!forcedS,
    excluded:best>0&&top.every(k=>!both.constraints.some(c=>c.arms.includes(both.keys.indexOf(k)))),
    strict,dominated:best>0&&top.every(k=>strict[k])}
  if(row.dominated)assert(row.excluded)
  if(row.excluded)assert(row.unforced&&kept<best)
  if(row.flip)assert(row.priorCost)
  if(row.unforced)assert(row.unforcedS)
  data.push(row)
}
writeFileSync(dest+'/values.gz',gzipSync(data.map(x=>JSON.stringify(x)+'\n').join('')))
writeFileSync(dest+'/clocks.json',JSON.stringify(times)+'\n')
console.log('extensions',data.length,data.filter(x=>x.unforced).length,data.filter(x=>x.dominated).length)

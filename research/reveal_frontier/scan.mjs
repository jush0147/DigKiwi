import {direct} from './direct.mjs'
import {compile} from './compile.mjs'
import {reduce} from './loss.mjs'
import {price,observation,normalize} from '../exit_map/price.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {types} from '../last_source/solver.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync,gzipSync} from 'node:zlib'
import assert from 'node:assert/strict'

const [src,dest]=process.argv.slice(2)
const modes=['legal','first','late','early','letters']
const N=JSON.parse(readFileSync(src+'/draw.json')).seeds.length
const rows=[],times=[]
prepare()
for(let i=0;i<N;i++){
  const game=gunzipSync(readFileSync(src+'/'+String(i).padStart(2,'0')+'.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
  for(const {observation:raw,decision,mask}of game.slice(0,-1)){
    const o=observation(raw)
    if(!o||!decision.inputs)continue
    assert.equal([...o.last].reduce((v,p)=>v|(1<<types.indexOf(p)),0),mask)
    const a=performance.now()
    const rep=compile(o)
    const b=performance.now()
    const alternate=rows.length%2===1
    const one=alternate?direct:reduce,two=alternate?reduce:direct
    const left=one(rep)
    const mid=performance.now()
    const right=two(rep)
    const end=performance.now()
    const {output,stats}=alternate?right:left
    const baseline=alternate?left:right
    const dt=[mid-b,end-mid]
    if(alternate)dt.reverse()
    times.push([i,raw.locked,...[b-a,...dt].map(v=>Math.round(v*1000))])
    const item={i,t:raw.locked,wide:normalize(raw,decision),o,unit:rep.unit,physical:rep.stats,stats,menu:{}}
    const {menu,unit}=price(o)
    const expected=Object.keys(menu).filter(k=>menu[k][1])
    assert.deepEqual(Object.keys(output).sort(),expected.sort(),JSON.stringify({i,t:item.t,output,menu}))
    if(expected.length){
      const rest=modes.slice(1).map(mode=>reduce(rep,mode).output)
      const checks=modes.slice(1).map(mode=>direct(rep,mode))
      for(const k of expected){
        const {first,keep,free,firstUpper,upper}=output[k]
        assert.equal(first*unit,menu[k][1]*rep.unit)
        assert.equal(firstUpper*unit,menu[k][3]*rep.unit)
        const enc=v=>[v.first,v.keep,v.free]
        const [r,l,e,w]=rest.map(v=>enc(v[k]))
        const legal=enc(output[k])
        assert.deepEqual(legal,baseline[k])
        for(const [j,q] of [r,l,e,w].entries())assert.deepEqual(q,checks[j][k])
        function weak(x,y){
          assert(x[2]<=y[2]&&(x[0]<y[0]||x[0]===y[0]&&x[1]<=y[1]))
        }
        weak(l,r);weak(r,legal);weak(legal,e);weak(legal,w)
        item.menu[k]={legal,r,l,e,w,firstUpper,upper}
      }
    }
    rows.push(item)
  }
  if(i%32===31)console.log(i+1,rows.length,rows.filter(r=>Object.keys(r.menu).length).length)
}
writeFileSync(dest+'/queries.gz',gzipSync(rows.map(z=>JSON.stringify(z)+'\n').join('')))
writeFileSync(dest+'/times.json',JSON.stringify(times)+'\n')

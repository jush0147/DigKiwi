// Collapse the fifth-move decision into one public bit when S is visible.
// Check every Boolean rule in which true means Z first, false T first.
import {readFileSync,writeFileSync} from 'node:fs'
import {plan,predict,afterHold} from '../../deploy/physics.mjs'
import {replay} from '../attainable/motion.mjs'
import {types,forms} from '../last_source/solver.mjs'
import assert from 'node:assert/strict'
import {gzipSync} from 'node:zlib'

const dir=process.argv[2]
const {raw,all,data}=JSON.parse(readFileSync(dir+'/check11.json'))
const get=(arm,r,order)=>all.find(p=>p.path[0][0]===data[arm].k&&p.r===r&&p.path[4][0][0]===order)
const special=1<<6|1<<8
const codes=Array.from({length:1024},(_,i)=>i)
const count=mask=>mask.toString(2).split('1').length-1
const pick=(z,s)=>z>>s&1?'4':'2'
const wins=z=>data[0].possible.filter(([y,r,s])=>get(0,+r,pick(z,s)).next[y]>>s&1)
const rules=codes.filter(z=>wins(z).length===30)
assert.equal(rules.length,32)
assert.deepEqual(rules.filter(z=>count(z)<=2),[special])
const summary={alwaysT:wins(0).length,alwaysZ:wins(1023).length,rules}
const trace=[],book=new Map()
let locks=0
for(const arm of [0,1]){
  const covered=[]
  for(const y of types)for(const r of [3,4])for(let s=0;s<10;s++)if(s!==r){
    const order=arm===0?pick(special,s):'IJL'.includes(y)?'4':'2'
    const z=get(arm,r,order)
    let o=structuredClone(raw)
    const keys=[]
    const letters='O'+y+types.replace(y,'')
    function apply(k){
      const t=keys.length,[p,rotation,column,dr]=k.split('/').map(Number)
      const inputs=replay(o,'',[[p,rotation,column,dr]],false).steps?.[0].keys
      if(!inputs)return false
      const info=raw.remaining-o.remaining+o.garbage_rows-5
      const signal=[arm,t,t>=2?y:'-',info>=1?r:'-',info>=2?s:'-'].join('/')
      const decision=JSON.stringify([k,inputs])
      if(book.has(signal))assert.equal(book.get(signal),decision)
      book.set(signal,decision)
      if(t===4){
        assert.equal(info>=2,arm===0)
        if(!arm)assert.equal(pick(special,Math.log2(o.rows[info-2]^1023)),order)
      }
      const landing=plan(o,{action:'play',piece:types[p],rotation,column,row:o.garbage_rows+dr,inputs})
      const v=predict(o,landing),a=afterHold(o,inputs[0]==='Hold')
      const rows=v.expected.slice()
      for(let j=0;j<v.refill;j++)rows[v.refill-j-1]=1023^(1<<((info+j)%2?s:r))
      o={rows,garbage_rows:v.garbage_rows,locked:v.locked,remaining:v.remaining,hold:a.hold,
        current:a.queue[0],next:[...a.queue.slice(1),letters[t]]}
      keys.push(inputs)
      locks++
      return true
    }
    for(const [k]of z.path)assert(apply(k))
    assert.deepEqual([o.rows.slice(o.garbage_rows).filter(Boolean),o.garbage_rows,o.hold],z.end)
    assert.equal(raw.remaining-o.remaining,6)
    if(z.next[y]>>s&1){
      let ok=false
      for(let turn=0;turn<4&&!ok;turn++)for(let x=0;x<10&&!ok;x++){
        // Only request candidate positions with the correct absolute bottom foot.
        const formsHere=forms[y].filter(f=>f.r===turn&&f.x===x&&f.rows[0]===1<<s)
        if(formsHere.length)ok=apply([types.indexOf(y),turn,x,-1].join('/'))
      }
      assert(ok)
      assert.equal(raw.remaining-o.remaining,7)
      covered.push(y+r+s)
    }
    trace.push({arm,y,r,s,keys})
  }
  assert.deepEqual(covered.sort(),data[arm].counts.natural)
}
Object.assign(summary,{worlds:trace.length,locks,decisions:book.size})
console.log(summary)
writeFileSync(dir+'/bit.json',JSON.stringify(summary,null,1)+'\n')
writeFileSync(dir+'/keys11.gz',gzipSync(trace.map(x=>JSON.stringify(x)+'\n').join('')))

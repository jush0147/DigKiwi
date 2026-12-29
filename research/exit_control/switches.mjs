// Auxiliary counterfactual only. The Wide executable receives one snapshot per line.
import {readFileSync,mkdtempSync,openSync,closeSync,writeFileSync,unlinkSync,rmdirSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {move,spawn,afterHold,predict,plan} from '../../deploy/physics.mjs'
import assert from 'node:assert/strict'
const {o,f,tests}=JSON.parse(readFileSync(0))
const cases=[]
for(const {plus,off,h} of tests)for(const seq of [plus,off])for(const keys of [f.good,f.other]){
  cases.push({seq,h,keys,state:o,trace:[]})
}
const dir=mkdtempSync('/tmp/exit-probe-'),path=dir+'/input'
function batch(){
  writeFileSync(path,cases.map(c=>JSON.stringify(c.state)).join('\n')+'\n')
  const fd=openSync(path,'r')
  let raw
  try {raw=execFileSync(process.argv[2],{stdio:[fd,'pipe','inherit'],encoding:'utf8',maxBuffer:1<<24})}
  finally {closeSync(fd);unlinkSync(path)}
  const answers=raw.trim().split('\n').map(line=>JSON.parse(line))
  assert.equal(answers.length,cases.length)
  return answers
}
for(let t=0;t<12;t++){
  const actions=t<f.good.length?null:batch()
  for(const [i,c]of cases.entries()){
    const a=c.state
    assert.equal(c.seq.slice(t,t+6),a.current+a.next.join(''))
    const inputs=actions?actions[i].inputs:c.keys[t]
    assert(inputs.length<=40&&inputs.at(-1)==='HD')
    c.trace.push([a,inputs])
    const landing=actions?plan(a,actions[i]):inputs.reduce((p,k)=>move(a,p,k),spawn(a.rows,a.current))
    const z=predict(a,landing)
    const rows=z.expected,d=o.remaining-z.remaining
    for(let j=0;j<z.garbage_rows;j++){
      const r=z.garbage_rows-j-1,v=1023^(1<<c.h[d+j])
      if(rows[r]===null)rows[r]=v
      assert.equal(rows[r],v)
    }
    const {hold}=afterHold(a,inputs[0]==='Hold')
    c.state={current:c.seq[t+1],next:[...c.seq.slice(t+2,t+7)],rows,hold,remaining:z.remaining,
             locked:z.locked,garbage_rows:z.garbage_rows}
  }
}
rmdirSync(dir)
console.log(JSON.stringify(cases.map(c=>({trace:c.trace,pieces:o.locked+12,remaining:c.state.remaining,status:'limit'}))))

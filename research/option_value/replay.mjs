// Independent key replay plus consistency of every common stream index.
// When Hold is empty its first use consumes an extra source letter.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {move,spawn,predict,afterHold,plan} from '../../deploy/physics.mjs'

const folder=process.argv[2]
const seeds=JSON.parse(readFileSync(folder+'/draw.json')).seeds
function read(name){return gunzipSync(readFileSync(folder+'/'+name)).toString().trim()}
const report={starts:0,triggered:0,wide:0,actual:0,probe:0,keys:0,commonHoles:0,commonPieces:0}
function stream(){return {q:new Map(),h:new Map()}}
function write(a,i,c){
  if(a.has(i))assert.equal(a.get(i),c)
  a.set(i,c)
}
function record(s,o){
  const index=o.locked+Number(o.hold!==null)
  assert.equal(o.next.length,5)
  for(const [j,v] of [o.current,...o.next].entries()){
    assert.ok('IOTSZJL'.includes(v))
    write(s.q,index+j,v)
    for(let z=index+j;z>0&&Math.floor((z-1)/7)===Math.floor((index+j)/7);z--)
      if(s.q.has(z-1))assert.notEqual(v,s.q.get(z-1))
  }
  for(let i=0;i<o.garbage_rows;i++){
    const n=100-o.remaining+i
    const b=1023^o.rows[o.garbage_rows-i-1]
    assert.ok(b>0&&!(b&(b-1)))
    write(s.h,n,b)
    if(s.h.has(n-1))assert.notEqual(b,s.h.get(n-1))
  }
}
function run(group,game,s,forced,shifted){
  const steps=game.trace
  let last
  for(const [i,[o,keys]] of steps.entries()){
    record(s,o)
    if(last){
      const {a,p}=last
      assert.deepEqual([o.remaining,o.locked,o.garbage_rows,o.hold],[p.remaining,p.locked,p.garbage_rows,a.hold])
      assert.deepEqual([o.current,...o.next].slice(0,a.queue.length),a.queue)
      assert.deepEqual(o.rows,p.expected.map((r,j)=>r??o.rows[j]))
    }
    if(!keys){assert.equal(game.status,'no_move');continue}
    assert.ok(keys.length>0&&keys.length<=40)
    let p
    try {p=spawn(o.rows,o.current)}
    catch(err){
      if(!shifted)throw err
      assert.match(err.message,/obstructed spawn/)
      p=shifted(o,i)
    }
    for(const [j,k] of keys.entries()){
      assert.ok(k!=='Hold'||!j)
      assert.equal(k==='HD',j===keys.length-1)
      p=move(o,p,k)
    }
    const a=afterHold(o,keys[0]==='Hold')
    assert.equal(a.piece,p.piece)
    if(forced&&i<3){
      const [id,rotation,column,y]=forced[i].split(',').map(Number)
      plan(o,{action:'play',inputs:keys,piece:'IOTSZJL'[id],rotation,column,row:y+o.garbage_rows})
    }
    last={a,p:predict(o,p)}
    report[group]++
    report.keys+=keys.length
  }
  if(last){
    assert.equal(last.p.remaining,game.remaining)
    assert.equal(last.p.locked,game.pieces)
    assert.equal(game.status==='finish',!game.remaining)
  }
}
export {run,stream,report,read,seeds}
if(process.argv.length===3){
for(const [i,seed] of seeds.entries()){
  const id=String(i).padStart(2,'0')
  const rows=read(id+'.jsonl.gz').split('\n').map(r=>JSON.parse(r))
  const end=rows.pop(), visit=JSON.parse(read(id+'.json.gz'))
  assert.equal(end.seed,seed)
  const status=end.status
  const wide=stream()
  run('wide',{trace:rows.map(r=>[r.observation,r.decision.inputs]),status,
               pieces:end.pieces,remaining:100-end.cleared},wide)
  report.starts++
  if(visit.t===null)continue
  report.triggered++
  const {t,menu:m,plans,worlds}=visit
  assert.equal(worlds.length,13)
  const histories=new Set()
  for(const [j,[ix,pair]] of worlds.entries()){
    assert.equal(!ix,!j)
    const s=stream()
    for(const [arm,game] of pair.entries()){
      assert.deepEqual(game.trace[0][0],rows[t].observation)
      assert.deepEqual(game.trace.slice(0,3).map(x=>x[1]),plans[arm])
      run(j?'probe':'actual',game,s,[...m.prefix,m.options[arm]])
    }
    assert.deepEqual(pair[0].trace.slice(0,2),pair[1].trace.slice(0,2))
    assert.deepEqual(pair[0].trace[2][0],pair[1].trace[2][0])
    const ab=pair[0].trace[2][0].next.slice(3).join('')
    assert.ok(Object.hasOwn(m.match,ab))
    if(j)histories.add(ab)
    else{
      for(const [kind,name] of [['h','commonHoles'],['q','commonPieces']]){
        for(const [n,c] of s[kind])if(wide[kind].has(n)){
          assert.equal(c,wide[kind].get(n))
          report[name]++
        }
      }
      if(end.status==='finish'&&pair.every(v=>v.status==='finish')){
        assert.equal(s.h.size,rows[t].observation.remaining)
        assert.equal(wide.h.size,100)
      }
    }
  }
  assert.equal(histories.size,12)
}
console.log(JSON.stringify(report))
}

import assert from 'node:assert/strict'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'
import {Worker,isMainThread,parentPort} from 'node:worker_threads'
import {rows} from '../conditional_covers/inputs.mjs'
import {graph} from '../conditional_covers/graph.mjs'
import {distance} from '../first_split/engine.mjs'
import {position} from '../horizon_reversal/positions.mjs'
import {solver,prepare} from './reverse.mjs'
import {plan} from '../../deploy/physics.mjs'

const base='research/conditional_covers/evidence/'
const records=readFileSync(base+'results.jsonl','utf8').trim().split('\n').map(JSON.parse)
const archive=gunzipSync(readFileSync(base+'graphs.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
function compare(i,{tree,stats,sizes}){
  const expected=archive[i]
  assert.deepEqual(stats,records[i].stats)
  assert.deepEqual(sizes,expected.sizes)
  assert.deepEqual(tree.map(l=>l.map(n=>n.id)),expected.physical)
  assert.deepEqual(tree.slice(0,5).map(l=>l.map(n=>n.actions.map(a=>a.to))),expected.raw)
  assert.deepEqual(tree.slice(0,5).map(l=>l.map(n=>n.actions.map(a=>a.key))),expected.labels)
  assert.deepEqual(tree[5].map(n=>n.values.map(m=>m.toString(16))),expected.term)
}
function trial(i){
  const {panel,i:j}=rows[i],pos=position(panel,j)
  const test={reachable:0,forty:0,replayed:0,longest:0,extra:0,maxExtra:0}
  function witness(a,g,h,f,y,inputs){
    // Only the first hole matters. Lower rows have alternating holes.
    const board=Array.from({length:g},(_,i)=>1023^(1<<((h+(g-1-i)%2)%10))).concat(a)
    while(board.length<20)board.push(0)
    plan({rows:board,current:f.p},{action:'play',piece:f.p,rotation:f.r,column:f.x,row:g+y,inputs})
    test.replayed++
    test.longest=Math.max(test.longest,inputs.length)
  }
  const shared=solver({witness}),solo=solver({reuse:0})
  function query(a,g,h,f,y){
    const ref=distance(a,g,h,f,y,false)
    for(const run of [solo,shared]){
      const got=run.query(a,g,h,f,y)
      if(!(got>=ref&&(got<=39||got===ref)))
        throw Error(JSON.stringify({i,a,g,h,f,y,got:String(got),ref:String(ref)}))
      if(run===shared&&Number.isFinite(ref)){
        test.reachable++
        if(ref===40)test.forty++
        test.extra+=got-ref
        test.maxExtra=Math.max(test.maxExtra,got-ref)
      }
    }
    return ref
  }
  compare(i,graph(pos,'keys',query))
  const s=shared.stats
  assert.equal(test.replayed,s.yes+s.hitYes)
  assert.equal(s.asked,s.yes+s.no+s.hitYes+s.hitNo+s.high+s.cut)
  return {panel,i:j,test,solo:solo.stats,shared:s}
}
function measured(fn){
  const tick=performance.now(),start=process.threadCpuUsage()
  const data=fn()
  const {user,system}=process.threadCpuUsage(start)
  return [data,user+system,Math.round(1000*(performance.now()-tick))]
}
function bench(reverse){
  const variants=['forward','solo','shared']
  const [,cpu,wall]=measured(prepare)
  console.log('panel,index,order,forward_us,solo_us,shared_us,forward_wall_us,solo_wall_us,shared_wall_us')
  console.log(['compile',-1,'-',0,cpu,cpu,0,wall,wall].join(','))
  for(let t=0;t<rows.length;t++){
    const i=reverse?rows.length-1-t:t
    const {panel,i:j}=rows[i],pos=position(panel,j)
    const order=['012','120','201','210','102','021'][i%6].split('').map(Number)
    if(reverse)order.reverse()
    const times=[],elapsed=[]
    for(const k of order){
      const [result,c,w]=measured(()=>graph(pos,'keys',k===0?null:solver({reuse:k===1?0:32}).query))
      compare(i,result)
      times[k]=c
      elapsed[k]=w
    }
    console.log([panel,j,order.map(k=>variants[k][0]+variants[k][1]).join('-'),...times,...elapsed].join(','))
  }
}
if(!isMainThread){
  parentPort.on('message',i=>parentPort.postMessage([i,trial(i)]))
}else if(process.argv[2]==='--bench'){
  bench(process.argv[3]==='reverse')
}else{
  const folder=process.argv[2]==='--save'?process.argv[3]:null
  assert(folder||process.argv.length===2)
  const file=join(folder||fileURLToPath(new URL('evidence/',import.meta.url)),'checks.jsonl')
  const out=[]
  const queue=records.map((r,i)=>i).sort((a,b)=>records[a].stats.bfs-records[b].stats.bfs)
  await Promise.all(Array.from({length:3},()=>new Promise((resolve,reject)=>{
    const worker=new Worker(new URL(import.meta.url))
    function send(){
      if(queue.length)worker.postMessage(queue.pop())
      else worker.terminate().then(resolve,reject)
    }
    worker.on('error',reject)
    worker.on('message',([i,v])=>{
      out[i]=v
      console.error(v.panel,v.i,v.shared.asked)
      send()
    })
    send()
  })))
  const data=out.map(v=>JSON.stringify(v)+'\n').join('')
  if(folder){
    mkdirSync(folder)
    writeFileSync(file,data,{flag:'wx'})
  }else assert(data===readFileSync(file,'utf8').replaceAll('\r\n','\n'),'evidence differs')
  console.log(folder?'Saved':'Verified',rows.length,'graphs and movement checks')
}

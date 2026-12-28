import {Worker,isMainThread,parentPort} from 'node:worker_threads'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {gzipSync,gunzipSync} from 'node:zlib'
import {join} from 'node:path'
import {rows,make} from './inputs.mjs'
import {compile} from './demands.mjs'
import {reduce,first,hex} from './reduce.mjs'
import {check,structural,reachable,size,evaluator,utility,terminals} from './query.mjs'
import assert from 'node:assert/strict'

function measured(f){
  const before=process.threadCpuUsage()
  const value=f()
  const {user,system}=process.threadCpuUsage(before)
  return [value,user+system]
}
function trial(i,bench){
  const r=rows[i]
  const {data,time}=make(i)
  const [base,btime]=measured(()=>structural(data.tree))
  const [{c,compact,small},ctime]=measured(()=>{
    const c=compile(data),compact=reduce(data,c),small=reachable(compact.reduced)
    return {c,compact,small}
  })
  const {reduced,classes,selected}=compact
  const scores=check(data,r,reduced,base,small,classes)
  const sizes=[data.tree,base,reduced,small].map(size)
  const info=first(data,c,r)
  const record={panel:r.panel,i:r.i,id:r.id,stats:data.stats,sizes,
    profiles:c.basis.map(x=>x.size),meets:c.stats.meets,peak:c.stats.peak,
    kept:selected.map(l=>l.reduce((n,a)=>n+a.length,0)),...info,scores}
  if(!bench){
    const shape=g=>g.slice(0,5).map(l=>l.map(node=>node.actions.map(a=>a.to)))
    const bundle={
      sizes:data.sizes,raw:shape(data.tree),small:shape(small),
      term:data.tree[5].map(node=>node.values.map(hex)),
      reps:small[5].map(node=>data.tree[5].indexOf(node)),
      labels:data.tree.slice(0,5).map(l=>l.map(node=>node.actions.map(a=>a.key))),
      physical:data.tree.map(l=>l.map(node=>node.id)),
      retained:selected.map(l=>l.map(es=>es.map(a=>a.key)))
    }
    return {record,graph:JSON.stringify(bundle)}
  }
  // Include query kernel only. All graphs and utility arrays already exist.
  const packed=terminals(data)
  const pay=Array.from({length:12},(_,j)=>utility(data.width[0],j))
  const fns=[base,small].map(tree=>evaluator(tree,data,packed))
  let checksum=0
  const loop=(index,n)=>{
    const f=fns[index]
    for(let j=0;j<n;j++)for(const u of pay)checksum+=f.run(u)[0]
  }
  for(let k=0;k<2;k++)loop(k,1)
  const times=[0,0]
  for(let pass=0;pass<4;pass++)for(let j=0;j<2;j++){
    const k=(i+pass+j)%2
    times[k]+=measured(()=>loop(k,2))[1]
  }
  return {record,timing:[r.panel,r.i,time[1],btime,ctime,...times,checksum]}
}

if(!isMainThread){
  parentPort.on('message',i=>parentPort.postMessage([i,trial(i,false)]))
}else{
  const bench=process.argv[2]==='--bench'
  const save=process.argv[2]==='--save'?process.argv[3]:null
  const target=join(save||'research/conditional_covers/evidence','results.jsonl')
  if(process.argv.length!==2)assert(save||bench,'use --save NEW_DIR or --bench')
  const results=Array(rows.length)
  const start=performance.now(),cpu=process.cpuUsage()
  if(bench){
    console.log('panel,index,graph_us,structural_us,cover_us,structural_96_us,cover_96_us,checksum')
    for(let i=0;i<rows.length;i++){
      const r=results[i]=trial(i,true)
      console.log(r.timing.join(','))
    }
  }else{
    // Long rows early. Preserve input order in the archived file.
    const queue=rows.map((r,i)=>[i,r.rows.reduce((n,x)=>n+x.stats.states,0)])
      .sort((a,b)=>a[1]-b[1]).map(x=>x[0])
    await Promise.all(Array.from({length:4},()=>new Promise((resolve,reject)=>{
      const worker=new Worker(new URL(import.meta.url))
      function send(){
        if(queue.length)worker.postMessage(queue.pop())
        else worker.terminate().then(resolve,reject)
      }
      worker.on('error',reject)
      worker.on('message',([i,v])=>{
        results[i]=v
        console.log(rows[i].panel,rows[i].i,v.record.sizes[3].join('/'))
        send()
      })
      send()
    })))
  }
  let text=''
  for(const v of results)text+=JSON.stringify(v.record)+'\n'
  if(save){
    mkdirSync(save)
    writeFileSync(target,text,{flag:'wx'})
  }else assert(text===readFileSync(target,'utf8').replaceAll('\r\n','\n'),'evidence differs')
  if(!bench){
    const file=join(save||'research/conditional_covers/evidence','graphs.jsonl.gz')
    const all=results.map(e=>e.graph+'\n').join('')
    if(save)writeFileSync(file,gzipSync(all,{level:9}),{flag:'wx'})
    else assert(gunzipSync(readFileSync(file)).toString()===all,'graph mismatch')
  }
  console.error(save?'Saved':'Verified',rows.length,'elapsed ms',Math.round(performance.now()-start),process.cpuUsage(cpu))
}

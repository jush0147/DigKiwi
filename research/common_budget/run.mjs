// Compare within a deterministic number of physical expansions or measure
// all incumbent discoveries during an interrupted wall-clock run.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gzipSync,gunzipSync} from 'node:zlib'
import {types} from '../last_source/solver.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {prepare} from '../physical_sharing/reverse.mjs'
import {search} from './search.mjs'
const file=name=>new URL('evidence/'+name,import.meta.url)
const jobs=readFileSync(file('jobs.jsonl'),'utf8').trim().split('\n').map(JSON.parse)
const reverse=process.argv.includes('--reverse'),timed=process.argv.includes('--clock')
const methods=timed?['rank','reserve','two','three','hybrid']:
  ['plain','rank','reserve','one','two','three','forced','hybrid','rank1024']
const data=[]
const clock=()=>performance.now()
const begin=clock()
prepare()
const setup=Math.round(1000*(clock()-begin))
if(timed){
  console.log('job,method,microseconds,nodes,abstract,stopped,events')
  console.log([-1,'setup',setup,0,0,0,''].join(','))
}else{
  console.log('job,method,microseconds')
  console.log([-1,'setup',setup].join(','))
}
for(let z=0;z<jobs.length;z++){
  const i=reverse?jobs.length-1-z:z
  const job=jobs[i]
  const order=methods.slice(i%methods.length).concat(methods.slice(0,i%methods.length))
  if(reverse)order.reverse()
  const row=[]
  for(const name of order){
    const method=name==='rank1024'?'rank':name
    const limit=timed?Infinity:name==='rank1024'?1024:256
    const start=clock()
    const r=search(job.obs,{method,limit,deadline:timed?start+3:Infinity})
    const elapsed=Math.round(1000*(clock()-start))
    assert(r.stats.nodes<=limit)
    for(const [key,mask] of Object.entries(r.arms)){
      const ok=[...(job.arms[key]||'')].reduce((n,p)=>n|1<<types.indexOf(p),0)
      assert((mask&~ok)===0,'false support')
    }
    assert(r.best<=job.values[1])
    if(!r.stopped)assert.equal(r.best,job.values[1])
    for(const [n,key,m] of r.events)assert(n<=limit&&count[m]<=job.arms[key].length)
    const {nodes,shapes,edges,walks,ends,abstract}=r.stats
    if(timed){
      const hits=r.events.map(([,k,m,,,,t])=>[Math.ceil(1000*(t-start)),k,m].join(' ')).join('|')
      console.log([i,name,elapsed,nodes,abstract,+r.stopped,hits].join(','))
    }else{
      row[methods.indexOf(name)]=[nodes,shapes,edges,walks,ends,+r.stopped,abstract,r.events]
      console.log([i,name,elapsed].join(','))
    }
  }
  if(!timed)data[i]=row
}
if(!timed){
  const pilot=data.map(r=>JSON.stringify(r.slice(0,3).map(m=>[...m.slice(0,6),m.at(-1)]))).join('\n')+'\n'
  assert(pilot===readFileSync(file('events.jsonl'),'utf8').replaceAll('\r\n','\n'))
  const raw=data.map(r=>JSON.stringify(r)).join('\n')+'\n'
  const path=file('traces.jsonl.gz')
  if(process.argv.includes('--save'))writeFileSync(path,gzipSync(raw),{flag:'wx'})
  else assert(raw===gunzipSync(readFileSync(path)).toString())
}
console.error('Checked',jobs.length,'jobs across',methods.length,'methods')

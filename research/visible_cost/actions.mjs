// A batch is a list of independent public questions. No seed, tape or next draw.
import {types,forms} from '../last_source/solver.mjs'
import {distance,place,spawn} from '../first_split/engine.mjs'
import {normalize} from '../exit_map/price.mjs'
import {replay} from '../attainable/motion.mjs'
import {plan,predict} from '../../deploy/physics.mjs'
import {readFileSync,mkdtempSync,openSync,closeSync,writeFileSync,unlinkSync,rmdirSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'

export function compile(o,count,players,ask) {
  const g=o.garbage_rows, cap=o.rows.slice(g)
  while(cap.at(-1)===0)cap.pop()
  const holes=o.rows.slice(g-count,g).reverse().map(x=>Math.log2(x^1023)).join('')
  const src=o.current+o.next.join('')
  assert(o.hold&&count>0&&count<=g&&o.next.length===5&&holes.length===count)
  let pool=types
  for(let j=0;j<6;j++){
    assert(pool.includes(src[j]))
    pool=pool.replace(src[j],'')
    if((o.locked+2+j)%7===0)pool=types
  }
  const inferred=pool.length===1?pool:''
  const root=ask(holes,o.hold+src+inferred,cap)
  const moves=[]
  const h=Number(holes[0])
  assert(spawn(cap,g,h,o.current))
  for(const p of new Set([o.current,o.hold])){
    if(!spawn(cap,g,h,p))continue
    const kept=p===o.current?o.hold:o.current
    for(const f of forms[p])for(let y=-1;y<=cap.length;y++){
      if(y===-1&&f.rows[0]!==1<<h)continue
      const b=place(cap,g,h,f,y)
      if(!b||distance(cap,g,h,f,y,false)+Number(p!==o.current)>40)continue
      const id=[types.indexOf(p),f.r,f.x,y].join('/')
      const tail=holes.slice(Number(y===-1))
      const pay=letters=>ask(tail,kept+src.slice(1)+letters,b[0])
      const before=pay(inferred)
      const row=[...pool].map(x=>pay(x+(pool.length===2?pool.replace(x,''):'')))
      moves.push({id,before,row})
    }
  }
  const indices=players.map(d=>{
    if(d.action!=='play')return -1
    const id=normalize(o,d)
    const j=moves.findIndex(v=>v.id===id)
    assert(j>=0,'missing physical move '+id)
    const v=predict(o,plan(o,d))
    assert.equal(v.digs,Number(d.row===g-1))
    return j
  })
  assert(indices[0]>=0)
  return {o,count,root,pool,moves,indices}
}

export function choose(question,values,players){
  const {o,count,root,pool,indices,moves}=question
  const costs=moves.map(({id,before,row})=>[id,1+values[before],...row.map(k=>1+values[k])])
  const w=costs[indices[0]]
  // Use a certified upper value in the relaxation for the replacement.
  // An alternative at the five-preparation reporting ceiling is ineligible.
  let best=-1,gain=0,pick=0
  for(const [i,a] of costs.entries()){
    const ceiling=1+count-Number(a[0].endsWith('/-1'))+5
    if(a.slice(2).some((v,k)=>v>=ceiling||v>w[k+2]))continue
    const saved=a.slice(2).reduce((s,v,k)=>s+w[k+2]-v,0)
    if(!saved)continue
    const expert=indices.indexOf(i)
    const label=expert>0?expert:4
    if(best<0||Number(label===4)<Number(pick===4)||
      ((label===4)===(pick===4)&&(saved>gain||saved===gain&&label<pick))){
      best=i;gain=saved;pick=label
    }
  }
  let keys=null
  if(pick===4){
    const move=costs[best][0].split('/').map(Number)
    keys=replay(o,'',[move],false).steps[0].keys
    assert(keys.length<=40)
  }else if(pick)keys=players[pick].inputs
  return {root:values[root],pool,indices,costs,pick,best,keys}
}
if(process.argv[1]===new URL(import.meta.url).pathname){
  const jobs=JSON.parse(readFileSync(0))
  const lines=[],groups=[]
  function ask(h,q,a){lines.push([h||'-',q,a.length,...a].join(' '));return lines.length-1}
  const tasks=jobs.map(({o,count,players})=>{
    const first=lines.length,t=performance.now()
    const v=compile(o,count,players,ask)
    groups.push([first,lines.length,performance.now()-t])
    return v
  })
  if(lines.length){
    const dir=mkdtempSync('/tmp/visible-'), path=dir+'/input'
    writeFileSync(path,lines.join('\n')+'\n')
    const fd=openSync(path,'r')
    let data
    try {data=execFileSync(process.argv[2],[String(lines.length)],{stdio:[fd,'pipe','inherit'],encoding:'utf8',maxBuffer:1<<25})}
    finally {closeSync(fd);unlinkSync(path);rmdirSync(dir)}
    const answer=data.trim().split('\n').map(x=>x.split(' ').map(Number))
    assert.equal(answer.length,lines.length)
    const values=answer.map(x=>x[0])
    for(const [i,j]of jobs.entries()){
      const [first,end,js]=groups[i]
      const cost=answer.slice(first,end).reduce((s,x)=>s+x[2],0)
      const v=choose(tasks[i],values,j.players)
      console.log(JSON.stringify({v,clock:[js,cost/1e6,end-first]}))
    }
  }
}

// Exploratory transfer to previously played positions. No policy change.
import {gunzipSync} from 'node:zlib'
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {forms} from '../last_source/solver.mjs'
import {spawn,place,distance} from '../first_split/engine.mjs'
import {cut} from './cut.mjs'

const totals=[],cases=[]
const free=(a,g,h,f,y)=>isFinite(distance(a,g,h,f,y,false))
for(let game=0;game<64;game++){
  const file='research/shape_credit/blind/'+String(game).padStart(2,'0')+'.jsonl.gz'
  const lines=gunzipSync(readFileSync(file)).toString().trim().split('\n').map(JSON.parse)
  const end=lines.pop()
  assert(end.strategy==='wide'&&end.pieces===lines.length)
  const t={locks:lines.length,used:0,fit:0,closed:0,certified:0,tries:0,
           eligible:0,kept:0,success:0,chosen:0,followed:0}
  totals.push(t)
  for(const [lock,{observation:o,decision:move}] of lines.entries()){
    const g=o.garbage_rows
    if(g<3||o.remaining<9||!o.hold)continue
    assert(g<=9)
    const h=Math.log2(1023^o.rows[g-1]),a=o.rows.slice(g)
    assert(Number.isInteger(h))
    while(a.length&&!a.at(-1))a.pop()
    if(a.length>11)continue
    t.used++
    for(const p of new Set([o.current,o.hold])){
      if(!spawn(a,g,h,p))continue
      const saved=p===o.current?o.hold:o.current
      // The second piece may be the newly current piece or the saved one.
      for(const q of new Set([saved,o.next[0]]))for(const f of forms[q]){
        if(f.rows[0]!==1<<h||!place(a,g,h,f,-1)||!spawn(a,g,h,q))continue
        t.fit++
        if(free(a,g,h,f,-1))continue
        t.closed++
        // The no-clear must restore g to nine. Certify that even the
        // lower relative spawn at that height is outside the closure.
        const C=cut(a,9,h,f)
        if(C)t.certified++
        const r={game,lock,p,q,held:q===saved,goal:[f.r,f.x],upper:Number(isFinite(distance(a,g,h,f,-1,true))),
          gates:C?[C.R.size,C.turns.length,C.stops.length]:null,total:0,passes:[]}
        cases.push(r)
        for(const e of forms[p])for(let y=0;y<=a.length;y++){
          const dest=place(a,g,h,e,y)
          if(!dest)continue
          const [b,height]=dest
          const clears=e.rows.some((w,k)=>(w|a[y+k])===1023)
          if(clears||!free(a,g,h,e,y))continue
          assert(height===9)
          t.tries++
          if(!place(b,9,h,f,-1)||!spawn(b,9,h,o.next[0])||!spawn(b,9,h,q))continue
          r.total++
          t.eligible++
          const code=C?C.test(b):4
          const win=Number(free(b,9,h,f,-1))
          assert(code||!win)
          if(!code)continue
          // Compare normalized occupied cells, allowing symmetric rotation IDs.
          const matches=(m,goal,row)=>m.piece===goal.p&&m.column===goal.x&&m.row===row&&
            forms[m.piece].find(u=>u.x===m.column&&u.r===m.rotation%(forms[m.piece].at(-1).r+1))?.shape===goal.shape
          const chosen=Number(matches(move,e,g+y))
          const followed=Number(chosen&&matches(lines[lock+1].decision,f,8))
          t.kept++
          t.success+=win
          t.chosen+=chosen*win
          t.followed+=followed
          r.passes.push([e.r,e.x,y,code,win,chosen,followed])
        }
      }
    }
  }
}
const raw=JSON.stringify({totals,cases})+'\n'
if(process.argv[2]==='--save')writeFileSync(process.argv[3],raw,{flag:'wx'})
else assert(raw===readFileSync(new URL('evidence/history.json',import.meta.url),'utf8').replaceAll('\r\n','\n'))
console.log(Object.fromEntries(Object.keys(totals[0]).map(k=>[k,totals.reduce((n,r)=>n+r[k],0)])))
for(let code=1;code<=4;code++){
  const matches=cases.flatMap(r=>r.passes.filter(x=>x[3]===code))
  console.log(code,matches.length,matches.filter(x=>x[4]).length)
}

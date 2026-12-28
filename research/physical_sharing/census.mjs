import assert from 'node:assert/strict'
import {writeFileSync,readFileSync} from 'node:fs'
import {forms,types} from '../last_source/solver.mjs'
import {place,open,distance} from '../first_split/engine.mjs'
import {cut} from './cut.mjs'

const g=9,all=Object.values(forms).flat()
const id=f=>[f.p,f.r,f.x]
const result=[],log=[]
let first=0,targets=0,shut=0
for(let h=0;h<10;h++)for(const f1 of all){
  const initial=place([],g,h,f1,0)
  if(!initial)continue
  const a=initial[0]
  first++
  for(const f of all){
    if(f.p===f1.p||f.rows[0]!==1<<h||!place(a,g,h,f,-1))continue
    targets++
    if(isFinite(distance(a,g,h,f,-1,false)))continue
    shut++
    const upper=Number(isFinite(distance(a,g,h,f,-1,true)))
    const C=cut(a,g,h,f)
    const info={h,one:id(f1),goal:id(f),upper,
      gates:C?[C.R.size,C.turns.length,C.stops.length]:null}
    const counts=Array.from({length:5},()=>[0,0])
    let candidates=0,legal=0
    for(const p of types){
      if(p===f1.p||p===f.p)continue
      for(const f2 of forms[p])for(let y=0;y<=a.length;y++){
        const next=place(a,g,h,f2,y)
        if(!next)continue
        candidates++
        if(!isFinite(distance(a,g,h,f2,y,false)))continue
        legal++
        const [b,height]=next
        assert.equal(height,g)
        if(!place(b,g,h,f,-1))continue
        const code=C?C.test(b):4
        const win=Number(isFinite(distance(b,g,h,f,-1,false)))
        assert(code||!win)
        counts[code][win]++
        if(code)log.push({h,one:id(f1),goal:id(f),two:[...id(f2),y],code,win,
                          direct:Number(open(a,g,f2,y))})
      }
    }
    result.push({...info,candidates,legal,counts})
  }
}
const output=JSON.stringify({first,targets,shut,result,passes:log})+'\n'
if(process.argv[2]==='--save')writeFileSync(process.argv[3],output,{flag:'wx'})
else assert(output===readFileSync(new URL('evidence/cuts.json',import.meta.url),'utf8').replaceAll('\r\n','\n'))
const sum=f=>result.reduce((s,r)=>s+f(r),0)
console.log({first,targets,shut,gravity:sum(r=>r.upper),certified:sum(r=>Number(!!r.gates)),
  candidates:sum(r=>r.candidates),legal:sum(r=>r.legal),
  counts:result[0].counts.map((v,i)=>v.map((_,j)=>sum(r=>r.counts[i][j]))),
  actual:sum(r=>Number(r.counts.some(([,n])=>n)))})

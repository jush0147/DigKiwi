// Enumerate all consecutive landing histories on the two pairs, checking
// inventory independently by playing each word through a literal Hold.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {position,start} from '../horizon_reversal/positions.mjs'
import {forms,types} from '../last_source/solver.mjs'
import {place,spawn,distance} from '../first_split/engine.mjs'
import {replay} from '../attainable/motion.mjs'
import {rows} from '../conditional_covers/inputs.mjs'
import {supply} from './supply.mjs'

const input=position('reference',135)
const index=rows.findIndex(v=>v.panel==='reference'&&v.i===135)
const file='research/conditional_covers/evidence/graphs.jsonl.gz'
const graph=JSON.parse(gunzipSync(readFileSync(file)).toString().split('\n')[index])
const words=[]
function emit(prefix){
  if(prefix.length===6)words.push(prefix)
  else for(const p of types)if(!prefix.includes(p))emit(prefix+p)
}
emit('')
assert.equal(input.h,'141862895')
assert.equal(input.mask,127)
const {seen,all}=supply(input.mask)
const pop=m=>m.toString(2).split('1').length-1
const bits=words.map((_,i)=>1n<<BigInt(i))
const id=f=>types.indexOf(f.p)
const parse=k=>k.split('/').map(Number)
const sum=a=>a.reduce((s,n)=>s+n,0)
const band=a=>a.toString(16)
const dug=Array.from({length:10},(_,x)=>Object.values(forms).flat().filter(f=>f.rows[0]===1<<x))
const table=i=>graph.term[i].map(t=>BigInt('0x'+t))
function prefix(parent){
  const path=[]
  for(let t=3;t>=0;t--){
    const i=graph.raw[t].findIndex(cs=>cs.includes(parent))
    path.unshift(parse(graph.labels[t][i][graph.raw[t][i].indexOf(parent)]))
    parent=i
  }
  assert.equal(parent,0)
  return path
}
function edge(parent,child){
  return parse(graph.labels[4][parent][graph.raw[4][parent].indexOf(child)])
}
function state(i){
  const [g,,d,held,,...a]=graph.physical[5][i].split('/')
  return {g:+g,d:+d,held,a:a.map(Number)}
}
function demo(path,word){
  const proof=replay(start(input,input.h,word[0]),word.slice(1),path,false)
  assert(proof.steps&&proof.steps.length===path.length)
  return {word,path,steps:proof.steps}
}
function menu(ids){
  const ms=ids.map(i=>table(i)[3])
  const union=ms.reduce((a,b)=>a|b,0n)
  const hidden=[],wins=[]
  for(let i=0;i<words.length;i+=2){
    assert.equal(words[i].slice(0,5),words[i+1].slice(0,5))
    const v=ms.map(m=>pop((m>>BigInt(i))&3n))
    const best=Math.max(...v)
    wins.push(best)
    if(best<pop((union>>BigInt(i))&3n))hidden.push(words[i].slice(0,5))
  }
  return {fixed:Math.max(...ms.map(pop)),legal:sum(wins),oracle:pop(union),hidden}
}

function pair(parent,ids){
  const first=prefix(parent)
  const caps=ids.map(state)
  assert(caps.every(s=>s.g===9&&s.d===3&&s.held==='T'))
  const B=caps.map(s=>s.a)
  const counts=Array(7).fill(0)
  counts[2]=-1
  const results=Array.from({length:6},()=>[0n,0n,0n,0n,0n])
  const levels=Array(6).fill(0),routes=[],splits=[]
  // For a fixed letter history, track the residual piece separately for
  // each of the 5,040 possible physical source words.
  function visit(i,boards,available,prefix,valid,mask){
    const g=9-i,h=+input.h[3+i]
    for(const f of dug[h]){
      const children=boards.map(a=>place(a,g,h,f,-1))
      assert.equal(!!children[0],!!children[1])
      if(!children[0])continue
      const next=[]
      let actual=0n
      for(const [w,held] of available){
        const cur=words[w][i]
        if(cur!==f.p&&held!==f.p)continue
        next.push([w,cur===f.p?held:cur])
        actual|=bits[w]
      }
      const p=id(f)
      assert.equal(actual,mask&seen[i][p][counts[p]+1])
      if(!next.length)continue
      levels[i]++
      const path=[...prefix,[p,f.r,f.x,-1]]
      const costs=boards.map(a=>{
        assert(g+a.length<=18)
        assert([...types].every(p=>spawn(a,g,h,p)))
        const n=distance(a,g,h,f,-1,false),u=distance(a,g,h,f,-1,true)
        assert(n!==40)
        return [Number.isFinite(n)?n:null,Number.isFinite(u)?u:null]
      })
      const pass=valid.map((ok,j)=>ok&&costs[j>>1][j%2]!==null)
      if(valid[0]&&valid[2]&&pass[0]!==pass[2])
        splits.push({path,costs,boards,words:next.length})
      pass.forEach((ok,j)=>{if(ok)results[i][j]|=actual})
      results[i][4]|=actual
      if(i===5){
        routes.push({path,pass,count:next.length,example:words[next[0][0]],mask:band(actual)})
      }else{
        counts[p]++
        visit(i+1,children.map(c=>c[0]),next,path,pass,actual)
        counts[p]--
      }
    }
  }
  visit(0,B,words.map((w,i)=>[i,'T']),[],Array(4).fill(true),all)
  const witnesses=[]
  for(let j=0;j<2;j++){
    for(let t=0;t<6;t++){
      assert.equal(results[t][2*j],results[t][2*j+1])
      if(t>=2)assert.equal(results[t][2*j],table(ids[j])[t-2])
    }
    const moves=[...first,edge(parent,ids[j])]
    const pre=demo(moves,words[0])
    assert.deepEqual(pre.steps.at(-1).cap,B[j])
    witnesses.push(pre)
    for(const r of routes)if(r.pass[2*j]){
      const proof=demo([...moves,...r.path],r.example)
      assert.equal(proof.steps.filter(s=>s.digs).length,9)
      witnesses.push(proof)
    }
  }
  return {parent,ids,caps,first,choices:ids.map(i=>edge(parent,i)),levels,
    scores:results.map(v=>v.map(pop)),splits,routes,witnesses,
    pair:menu(ids),full:menu(graph.raw[4][parent])}
}

// A constructive check of the alternative from the unrestricted menu.
function finish(a,g,d,held,word){
  if(d===9)return []
  if(9-d>word.length)return null
  const cur=word[0],h=Number(input.h[d])
  if(!spawn(a,g,h,cur))return null
  for(const p of new Set([cur,held])){
    if(!spawn(a,g,h,p))continue
    for(let y=-1;y<=(9-d===word.length?-1:a.length);y++)
      for(const f of forms[p]){
        if(y===-1&&f.rows[0]!==1<<h)continue
        const result=place(a,g,h,f,y)
        if(!result||distance(a,g,h,f,y,false)+Number(cur!==p)>40)continue
        const tail=finish(...result,d+Number(y===-1),cur===p?held:cur,word.slice(1))
        if(tail)return [[id(f),f.r,f.x,y],...tail]
      }
  }
  return null
}
const shift=pair(172,[1059,1060]),fork=pair(165,[1021,1022])
assert.equal(fork.pair.hidden.length,16)
const rescue=[]
for(const prefix of fork.pair.hidden){
  const i=words.findIndex(w=>w.startsWith(prefix))
  const both=graph.raw[4][165].filter(j=>((table(j)[3]>>BigInt(i))&3n)===3n)
  assert.deepEqual(both,[996])
  const paths=[]
  for(const w of [i,i+1]){
    const j=table(1021)[3]&bits[w]?0:1
    const route=fork.routes.find(r=>r.pass[2*j]&&(BigInt('0x'+r.mask)&bits[w]))
    const special=demo([...fork.first,fork.choices[j],...route.path],words[w])
    const {a,g,d,held}=state(996)
    const common=demo([...fork.first,edge(165,996),...finish(a,g,d,held,words[w])],words[w])
    assert.equal(common.steps.filter(s=>s.digs).length,9)
    paths.push({special,common})
  }
  // The critical T is committed before learning the sixth letter.
  assert.deepEqual(paths[0].common.steps.slice(0,5),paths[1].common.steps.slice(0,5))
  rescue.push(paths)
}
const raw=JSON.stringify({shift,fork,rescue})+'\n'
if(process.argv[2]==='--save')writeFileSync(process.argv[3],raw,{flag:'wx'})
else assert(raw===readFileSync(new URL('evidence/twins.json',import.meta.url),'utf8').replaceAll('\r\n','\n'))
for(const v of [shift,fork])console.log(v.ids,v.scores,v.levels,v.splits.length,v.pair,
  [v.full.fixed,v.full.legal,v.full.oracle])

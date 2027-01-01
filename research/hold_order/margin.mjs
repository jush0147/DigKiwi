// Post-trial question. Guarantee eight digs in ten with prescribed Hold,
// then maximize the number of (tail, next source) pairs with a ninth dig.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {query,decode,group} from './search.mjs'
import {matrix,lock} from '../exit_control/paths.mjs'
import {replay} from '../attainable/motion.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {distance} from '../lifeline/floor.mjs'

const games=gunzipSync(readFileSync('blind/wide.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
const words=readFileSync(process.argv[2],'utf8').trim().split('\n').map(JSON.parse)
const extensions=r=>Object.keys(r.extra).join('')
// Invert the remaining swaps from a known played suffix and final Hold.
// At each step the last placed piece came either from Current or from Hold.
function lifts(h,played){
  if(!played)return [h]
  const last=played.at(-1),rest=played.slice(0,-1)
  return [...lifts(h,rest).map(w=>w+last),...lifts(last,rest).map(w=>w+h)]
}
function solve(o,{i,t,h,answers},{hits,z,pool},reduced){
  const {H,rem}=matrix(o)
  const rows=hits.filter(v=>v.r===h)
  const byEnd=new Map()
  for(const r of rows){
    if(!byEnd.has(r.end)){
      const [,g,...a]=r.end.split(',').map(Number)
      const extra={}
      for(const next of types)for(const p of new Set([next,h])){
        const f=forms[p].find(f=>f.rows[0]===1<<H[8]&&lock(a,g,H[8],f,-1,rem-8)&&
                    distance(a,g,H[8],f,-1,false)+Number(p!==next)<=40)
        if(f){extra[next]=[types.indexOf(p),f.r,f.x,-1];break}
      }
      byEnd.set(r.end,extra)
    }
    r.extra=byEnd.get(r.end)
  }
  // Restore masks on the reduced leaves alone. Cross-check against
  // the full search, which we retain to measure the cost in value.
  const masks=new Map()
  for(const [j,w] of z.words.entries())if(w[0]===h){
    const valid=lifts(h,w.slice(1))
    assert.equal(new Set(valid).size,8)
    assert(valid.every(a=>z.words.includes(a)))
    masks.set(1<<j,valid.reduce((m,u)=>m|1<<z.words.indexOf(u),0))
  }
  const lifted=reduced.hits.filter(r=>r.r===h).map(r=>({...r,mask:masks.get(r.mask),extra:byEnd.get(r.end)}))
  const sig=r=>[r.mask,r.end,...r.path].join('/')
  assert.deepEqual(lifted.map(sig).sort(),rows.filter(r=>r.mask&z.first[h]).map(sig).sort())
  // For every full-search leaf, reconstruct the arriving reserve r
  // and the first slot where it is played. No tail simulation required.
  for(const row of rows){
    const path=row.path.map(a=>types[decode(a)[0]])
    let r=o.hold
    for(const [j,c] of [o.current,...o.next].entries()){
      if(c!==path[j]){assert.equal(path[j],r);r=c}
    }
    const tail=path.slice(6).join(''),k=tail.indexOf(r)
    assert(k>=0)
    const rest=tail.replace(r,'')
    const rep=z.words.indexOf(h+rest)
    assert(rep>=0)
    let mask=masks.get(1<<rep)
    for(const [j,w] of z.words.entries())if(!w.startsWith(rest.slice(0,k)))mask&=~(1<<j)
    assert.equal(mask,row.mask)
    row.slot=k+1
  }
  const available=(w,options)=>options.filter(r=>r.mask&1<<z.words.indexOf(w))
  const canonical=w=>h+w.replace(h,'')
  const worlds=z.words.flatMap(w=>[...types].map(p=>w+p))

  // One action now. Split once the new preview arrives. At lock six all
  // five letters relevant to this payoff are known.
  function best(j,worlds,options){
    if(!options.length)return null
    if(j===3){
      // Three reveals determine the whole tail. Placements four and
      // five must be shared before the first new-bag letter is known.
      assert(worlds.length===7)
      let opt=null
      for(const a of group(options,r=>r.path[3]+'_'+r.path[4]).values()){
        const routes={}
        let n=0
        for(const w of worlds){
          const ok=a.find(r=>r.extra[w[4]])
          if(ok)n++
          routes[w]=ok??a[0]
        }
        if(!opt||n>opt.n)opt={n,routes}
        if(n===7)break
      }
      return opt
    }
    const splits=[...group(worlds,v=>v[j]).values()]
    let result=null
    for(const choices of group(options,v=>v.path[j]).values()){
      let score=0
      const routes={}
      for(const set of splits){
        const applicable=choices.filter(r=>set.some(w=>r.mask&1<<z.words.indexOf(w.slice(0,4))))
        const ans=best(j+1,set,applicable)
        if(!ans){score=-1;break}
        score+=ans.n
        Object.assign(routes,ans.routes)
      }
      if(score>=0&&(!result||score>result.n))result={n:score,routes}
      if(score===worlds.length)break
    }
    return result
  }
  function run(choose){
    let wins=0
    const scripts=worlds.map(word=>{
      const w=word.slice(0,4),c=word[4],r=choose(w,c)
      const path=r.path.map(decode)
      if(r.extra[c]){path.push(r.extra[c]);wins++}
      const {steps}=replay(o,word,path,false)
      assert(steps.length===path.length)
      return {word,end:r.end,keys:steps.map(v=>v.keys)}
    })
    return {wins,scripts}
  }
  function policy(reduced,allowed=rows){
    const {n,routes}=best(0,worlds.filter(w=>!reduced||w.startsWith(h)),allowed)
    const v=run((w,c)=>routes[(reduced?canonical(w):w)+c])
    assert.equal(v.wins,n*(reduced?4:1))
    return v
  }
  const score=Object.fromEntries(z.words.map(w=>[w,[...types].filter(c=>available(w,rows).some(v=>v.extra[c])).join('')]))
  const total=Object.values(score).reduce((n,s)=>n+s.length,0)
  const full=policy(false),tight=policy(true),expanded=policy(false,lifted)
  const second=policy(false,rows.filter(v=>v.slot<=2)),third=policy(false,rows.filter(v=>v.slot<=3))
  assert(expanded.wins<=second.wins&&second.wins<=third.wins&&third.wins<=full.wins)

  // Reuse only the six scripts from the minimum-exit witness. Commit
  // the canonical first six placements. Match the prefix exactly.
  const library=answers.map(a=>{
    const r=rows.find(v=>JSON.stringify(v.path.map(decode))===JSON.stringify(a.path))
    assert(r&&r.end===a.end&&available(a.word,[r]).length)
    return {...r,rep:a.word,stem:r.path.slice(0,6).join()}
  })
  assert.equal(library.length,6)
  const catalog=library.map(r=>({rep:r.rep,end:r.end,extra:extensions(r),stem:r.stem,
                                 valid:z.words.filter(w=>available(w,[r]).length)}))
  const def=w=>library.find(v=>v.rep===canonical(w))
  const options=w=>available(w,library).filter(v=>v.stem===def(w).stem)
  const route=w=>options(w).reduce((a,b)=>extensions(a).length>=extensions(b).length?a:b,def(w))
  const naive=run(def)
  const routed=run(route)
  const informed=run((w,c)=>options(w).find(r=>r.extra[c])??route(w))
  const choices=Object.fromEntries(z.words.map(w=>[w,route(w).rep]))
  assert(naive.wins<=routed.wins&&routed.wins<=informed.wins&&informed.wins<=full.wins)
  assert(naive.wins<=tight.wins&&tight.wins<=full.wins&&full.wins<=total)
  assert(informed.wins<=expanded.wins&&tight.wins<=expanded.wins&&expanded.wins<=full.wins)
  return {i,t,h,pool,total,score,catalog,choices,paths:[1,2,3,4].map(k=>rows.filter(v=>v.slot<=k).length),
          naive,routed,informed,tight,expanded,second,third,full}
}
for(const set of group(words.filter(x=>!x.clean),v=>v.i+'_'+v.t).values()){
  const {i,t}=set[0],o=games[i][t].observation
  const data=query(o),reduced=query(o,true)
  for(const v of set)console.log(JSON.stringify(solve(o,v,data,reduced)))
}

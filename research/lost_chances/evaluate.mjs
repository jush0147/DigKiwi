// Offline auditor. A root search uses one public state. Only this caller
// matches its contingent policy and scores against the realized play.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {performance} from 'node:perf_hooks'
import {check} from './shadow.mjs'
import {solve,solution,types} from './solve.mjs'
import {normalize} from '../exit_map/price.mjs'
function action({observation:o,decision:d}){
  if(d.action!=='play')return -1
  const [p,r,x,y]=normalize(o,d).split('/').map(Number)
  return p*4096+r*512+x*32+y+1
}
function menu(n,i){
  return Array.from(n.arcs,([key,m])=>[key,m.q[i],m.possible[i]]).filter(v=>v[1])
}
function contrast(root){
  // Extremal witnesses at any viable public prefix. No frequency claims
  // about decisions an agent would actually encounter.
  const examples={}
  const prefix=[]
  function visit(n){
    if(n.j>=n.width.length-1)return
    for(let i=0;i<n.value.length;i++){
      const v=n.value[i],o=n.oracle[i]
      if(!v)continue
      const a=menu(n,i)
      const highest=Math.max(...a.map(x=>x[2]))
      const greedy=Math.max(...a.filter(x=>x[2]===highest).map(x=>x[1]))
      const cases={misrank:v-greedy,
        hidden:v-Math.min(v,...a.filter(x=>x[2]===o).map(x=>x[1])),
        priced:o-Math.max(...a.filter(x=>x[1]===v).map(x=>x[2]))}
      for(const [kind,k]of Object.entries(cases)){
        if(k<=0)continue
        const score=k*24/n.width[n.j]
        if(!examples[kind]||score>examples[kind].score)
          examples[kind]={score,prefix:prefix.slice(),i,v,o,a}
      }
    }
    for(const [k,m]of n.arcs){
      prefix.push(k)
      visit(m)
      prefix.pop()
    }
  }
  visit(root)
  return examples
}
function follow(root,w,c,actions,hit){
  const width=root.width,m=width.length-2,L=7+m
  const bit=1<<c
  const sequence=[]
  let n=root
  const possible=Boolean(n.support[w]&bit)
  let realized=possible,kill=null,firstRegret=null
  for(let j=0;j<=m;j++){
    const i=Math.floor(w/width[j]),i1=Math.floor(w/width[j+1])
    const key=actions[j],child=n?.arcs.get(key)
    const v=n?.value[i]??0,o=n?.oracle[i]??0
    const q=child?.q[i]??0,p=child?.possible[i]??0
    const survives=Boolean(child?.support[w]&bit)
    assert(!survives||realized)
    const value=j===m?+survives:(child?.value[i1]??0)
    const scenarios=7*width[j]
    const scale=168/scenarios
    const loss=(v-q)*scale,deleted=(o-p)*scale
    const luck=value*(j===m?168:168/(7*width[j+1]))-q*scale
    assert(loss>=0&&deleted>=0&&p>=q)
    if(!firstRegret&&loss)firstRegret=j+1
    if(realized&&!survives)kill=j+1
    sequence.push({key,v,o,q,p,scenarios,loss,deleted,luck,survives})
    n=child
    realized=survives
  }
  // At this point all relevant sources needed for the local task are public.
  // Extra landing alternatives on the last lock cannot change the time
  // of first loss. A successful Wide lock there is observed directly.
  let late=0,backup=null,common=null
  if(realized&&!hit){
    let best=-1
    for(const r of n.rows)if(r.mask&(1<<w)&&r.bonus.mask&bit){
      let k=m+1
      while(k<r.path.length&&actions[k]===r.path[k])k++
      if(k>best){
        best=k
        backup=r.bonus.last?[...r.path,r.bonus.last[c]]:r.path
      }
    }
    assert(best>=m+1&&best<L&&backup.length>best)
    common=best
    kill=best+1
    if(!firstRegret)firstRegret=kill
    late=168
  }
  if(hit)assert(realized)
  assert(Boolean(kill)===Boolean(possible&&!hit))
  const loss=late+sequence.reduce((n,v)=>n+v.loss,0)
  const luck=sequence.reduce((n,v)=>n+v.luck,0)
  assert.equal(root.value[0]*(24/width[0])+luck-loss,168*Number(hit))
  return {possible,kill,firstRegret,loss,luck,late,backup,common,sequence}
}
export function measure(tr,end,t){
  const o=tr[t].observation
  const start=performance.now()
  const {root,words,stats}=solve(o)
  const ms=performance.now()-start
  const m=words[0].length,L=7+m
  const policy={}
  for(let w=0;w<words.length;w++)for(let c=0;c<7;c++){
    const route=solution(root,w,c)
    if(route)policy[words[w]+types[c]]=route
  }
  assert.equal(Object.keys(policy).length,root.value[0])
  const early={t,m,pool:[...new Set(words[0])].join(''),v:root.value[0],o:root.oracle[0],
               support:[...root.support],actions:menu(root,0),examples:contrast(root),policy,stats,ms}
  // An early terminal failure may truncate the revealed tape.
  if(!tr[t+m+1])return {...early,missing:true}
  const actual=tr[t+m+1].observation.next.slice(-m-1).join('')
  const w=words.indexOf(actual.slice(0,m)),c=types.indexOf(actual[m])
  assert(w>=0&&c>=0)
  const actions=tr.slice(t,t+L).map(action)
  const hit=o.remaining-(tr[t+L]?.observation.remaining??100-end.cleared)>=m+5
  const result=follow(root,w,c,actions,hit)
  return {...early,actual,hit,...result}
}
export function run(tr,end){
  const output=[]
  for(const [t,{observation:o,decision:d}]of tr.entries()){
    const m=7-t%7
    if(o.hold&&m>=2&&m<=4&&o.garbage_rows>=m+5&&t+7+m<=240&&d.action==='play')output.push(measure(tr,end,t))
  }
  return {windows:output,jobs:check(tr,output)}
}
if(process.argv[1]?.endsWith('/evaluate.mjs')){
  const tr=readFileSync(0,'utf8').trim().split('\n').map(JSON.parse)
  const end=tr.pop()
  assert(end.strategy==='wide'&&end.source==='reject'&&end.bound===null&&end.limit===240)
  console.log(JSON.stringify(run(tr,end)))
}

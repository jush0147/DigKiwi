// Independent combination of success masks. After u plays the entire
// usable source is public. Working backward, group the revealed word
// by its parent, sum over the next letters, then maximize over actions.
import {enumerate,words} from './routes.mjs'
import {matrix,normalize} from '../exit_control/paths.mjs'
import {lines} from '../separate/archive.mjs'
import {panel} from './panel.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'

function add(table,key){
  if(!table.has(key))table.set(key,new Set())
  return table.get(key)
}
export function compressed(o,L,wide,history){
  const u=L-6
  assert(u>=1&&u<=6)
  const {word,played}=history
  const pool=matrix(o).pool,bag=words(pool,u),actual=bag.indexOf(word)
  assert(actual>=0)
  const along=Array.from({length:u},(_,j)=>({
    before:0,choice:0,after:0,total:bag.filter(w=>w.startsWith(word.slice(0,j))).length,
    next:bag.filter(w=>w.startsWith(word.slice(0,j+1))).length}))
  let deepest=-1
  const all=new Set(),six=new Map(),heads=new Map(),first=new Map()
  let single=0,routes=0
  const p=enumerate(o,L,({steps,indices})=>{
    if(indices.includes(actual)){
      let j=0
      while(j<steps.length&&steps[j].join('/')===played[j])j++
      deepest=Math.max(j,deepest)
    }
    const m=steps.slice(0,6).map(a=>a.join('/'))
    const a=add(six,m.join(' ')),b=add(heads,m.slice(0,u).join(' ')),c=add(first,m[0])
    for(const i of indices){all.add(i);a.add(i);b.add(i);c.add(i)}
    single=Math.max(single,indices.length)
    routes++
  })
  // A terminal cylinder needs no further decisions. No selected
  // horizon here can finish before all u relevant reveals.
  assert(u<=o.remaining)
  let layer=new Map()
  for(const [k,set]of heads){
    const counts=new Map()
    for(const i of set)counts.set(p.bag[i],1)
    layer.set(k,counts)
  }
  const fixed=[...six.values()].reduce((v,set)=>Math.max(v,set.size),0)
  const front=[]
  let wideFirst=0,oracleFirst=0
  for(let j=u;j>0;j--){
    const next=new Map()
    let best=0
    for(const [key,m]of layer){
      const prev=key.split(' ').slice(0,-1).join(' ')
      if(!next.has(prev))next.set(prev,new Map())
      const parent=next.get(prev),subtotal=new Map()
      let n=0
      for(const [w,v]of m){
        const prefix=w.slice(0,-1)
        subtotal.set(prefix,(subtotal.get(prefix)??0)+v)
        n+=v
      }
      if(key===played.slice(0,j).join(' ')){
        along[j-1].choice=subtotal.get(word.slice(0,j-1))??0
        along[j-1].after=m.get(word.slice(0,j))??0
      }
      for(const [x,v]of subtotal)parent.set(x,Math.max(parent.get(x)??0,v))
      best=Math.max(best,n)
      if(j===1){
        if(key===wide)wideFirst=n
        oracleFirst=Math.max(oracleFirst,first.get(key).size)
      }
    }
    along[j-1].before=next.get(played.slice(0,j-1).join(' '))?.get(word.slice(0,j-1))??0
    front.unshift(best)
    layer=next
  }
  const legal=front[0],reachable=all.size
  assert(single<=fixed&&fixed<=legal&&legal<=oracleFirst&&oracleFirst<=reachable)
  assert.equal(along[0].before,legal)
  assert.equal(along[0].choice,wideFirst)
  for(let j=0;j<u;j++){
    assert(along[j].before>=along[j].choice&&along[j].choice>=along[j].after)
    if(j)assert.equal(along[j-1].after,along[j].before)
  }
  assert.equal(along.at(-1).after,Number(deepest>=u))
  assert(!history.finish||deepest===played.length)
  assert(history.finish||deepest<played.length)
  const outcome=history.finish?'finish':deepest>=u?'late':along.find(v=>v.before&&!v.after)?.choice?'reveal':legal?'action':'zero'
  return {word,deepest,along,outcome,worlds:p.bag.length,geo:p.stats.geometric,nodes:p.stats.nodes,routes,reachable,
          oracleFirst,legal,front,fixed,wideFirst,single}
}
if(import.meta.filename===process.argv[1]){
  const prev=readFileSync('results/panel.jsonl','utf8').trim().split('\n').map(JSON.parse)
  let k=0,prevGame,game
  for(let n=0;n<=2;n++)for(const {o,wide,...v}of panel(n)){
    if(prevGame!==v.i){
      game=lines('../return_path/blind/'+String(v.i).padStart(2,'0')+'.jsonl.gz').filter(x=>x.observation)
      prevGame=v.i
    }
    const played=game.slice(v.t,v.t+v.L).map(r=>normalize(r.observation,r.decision))
    const word=game.slice(v.t+1,v.t+v.L-5).map(r=>r.observation.next[4]).join('')
    const h=compressed(o,v.L,wide,{word,played,finish:game.length<=v.t+v.L})
    if(n<2){
      const b=prev[k]
      for(const field of ['i','t','g','L','wide','worlds','routes','reachable','legal','wideFirst','single'])
        assert.equal(({...v,wide,...h})[field],b[field])
      assert.deepEqual(h.front,b.common.slice(0,h.front.length))
      assert.equal(h.fixed,b.common.at(-1))
    }
    k++
    console.log(JSON.stringify({...v,wide,...h}))
    if(k%100===0)console.error(k)
  }
  assert.equal(k,827)
}

// Post hoc Pareto check. Share the physical enumerator, reconstruct
// the whole upper envelope without scalarization or large coefficients.
import assert from 'node:assert/strict'
import {price,observation} from './price.mjs'
import {count} from '../one_more_dig/matrix.mjs'
import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'

const zero=[[0,0]]
function prune(rows){
  const kept=[]
  for(const p of rows.sort(([a,b],[c,d])=>c-a||d-b))
    if(!kept.length||kept.at(-1)[1]<p[1])kept.push(p)
  return kept
}
function cross(a,b){
  return prune(a.flatMap(([x,y])=>b.map(([s,t])=>[x+s,y+t])))
}
function total(groups){return groups.reduce(cross,zero)}
function union(v){
  const a=[]
  for(const m of v)for(let j=0;j<m.length;j++)a[j]|=m[j]
  return a
}
function lists(b){
  return [...b.values()].map(r=>[...r.byPrefix.values()])
}
function pareto({visible,table},old){
  return total(table.map((b,i)=>{
    if(!b.size)return zero
    const rates=(x,j)=>[count[x&old[i][j]],count[x]]
    if(visible){
      const menus=lists(b).map(union)
      return total(Array.from({length:10},(_,h)=>prune(menus.map(v=>
        total(v.map((x,j)=>[rates(x&1<<h,j)]))[0]))))
    }
    return prune(lists(b).flatMap(prefixes=>
      total(prefixes[0].map((_,j)=>prune(prefixes.map(v=>rates(v[j],j)))))))
  }))
}
const [s,d]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(f)).toString().trim().split('\n').map(JSON.parse)
const out=[]
for(const z of read(d+'/survey.gz')){
  if(!z.pairs)continue
  const raw=read(s+'/'+String(z.i).padStart(2,'0')+'.jsonl.gz')[z.t].observation
  const o=observation(raw)
  const {arms,menu}=price(o)
  assert.deepEqual(z.menu,menu)
  for(const p of z.pairs){
    const sets=k=>arms[k].table.map(b=>union(lists(b).flat()))
    const old=sets(p.before),next=sets(p.after)
    const curve=pareto(arms[p.after],old)
    assert.deepEqual(curve[0],[p.canSave,p.atSave])
    assert.deepEqual(curve.at(-1),[p.retained,p.w])
    assert.equal(old.flat().reduce((s,m)=>s+count[m],0),p.u)
    assert.equal(old.reduce((s,v,i)=>s+v.reduce((r,m,j)=>r+count[m&next[i][j]],0),0),p.overlap)
    out.push({i:z.i,t:z.t,unit:z.unit,raw,...p,old,next,curve})
  }
}
writeFileSync(d+'/frontier.jsonl',out.map(q=>JSON.stringify(q)+'\n').join(''))
console.log('Reconstructed',out.length,'curves,',out.filter(z=>z.curve.length>1).length,'with a tradeoff')

// An upper bound that ignores spawn, kicks, ceiling, height changes from
// refills and key budget. Keep support, occupied cells, and full row removal.
// The only dig bound is one per piece. No hole-access pruning from #359.
import rules from '../../support/guideline.json' with {type:'json'}
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const forms={}
for(const [p,v]of Object.entries(rules.minos)){
  let cells=v.coords
  const poses=new Map()
  for(let r=0;r<4;r++){
    const lo=Math.min(...cells.map(c=>c[1])),bottom=Math.min(...cells.map(c=>c[0]))
    for(let x=0;x<=9-Math.max(...cells.map(c=>c[1]))+lo;x++){
      const rows=[]
      for(const [y,j] of cells)rows[y-bottom]|=1<<(x+j-lo)
      poses.set(rows.join(','),rows)
    }
    cells=cells.map(([i,j])=>[j,-i])
  }
  forms[p]=[...poses.values()]
}
assert.equal(Object.values(forms).flat().length,162)
export function upper(q,H,arm,limit,goal){
  const [d0,,r0,...cap]=arm.end.split('/')
  let visited=0
  function visit(a,r,d,t){
    if(d>=goal)return true
    if(goal-d>limit-t)return false
    visited++
    const h=H[d],cur=q[t],gap=1<<h
    for(const p of cur===r?[r]:[r,cur]){
      for(const f of forms[p]){
        for(let y=-1;y<=(goal-d===limit-t?-1:a.length);y++){
          if(y<0&&f[0]!==gap)continue
          let ok=true,support=y<0
          for(let k=Math.max(0,-y);k<f.length;k++){
            const i=y+k
            if(a[i]&f[k]){ok=false;break}
            if((i?a[i-1]:1023-gap)&f[k])support=true
          }
          if(!ok||!support)continue
          const b=a.slice()
          for(let k=Math.max(0,-y);k<f.length;k++)b[k+y]|=f[k]
          if(visit(b.filter(m=>m!==1023),p===cur?r:cur,d+Number(y===-1),t+1))return true
        }
      }
    }
    return false
  }
  const exceeds=visit(cap.map(Number),r0,+d0,2)
  return {exceeds,visited}
}
if(import.meta.filename===process.argv[1]){
  const data=JSON.parse(readFileSync('results/reveal.json'))
  const roots=JSON.parse(readFileSync('results/choices.json'))
  const result=[]
  const cache=new Set()
  for(const row of data){
    const {t,i,paths}=row
    const {o,arms}=roots.find(r=>r.t===t)
    const H=o.rows.slice(0,9).reverse().map(x=>Math.log2(1023^x))
    for(const [xy,a]of Object.entries(paths)){
      const q=o.current+o.next.join('')+xy
      for(const k of [6,7,8]){
        const suffix=xy.slice(0,k-6)
        const id=[t,i,k,suffix].join('/')
        if(cache.has(id))continue
        cache.add(id)
        const bound=i===0?a.scores[k-2]:Math.max(...data.filter(v=>v.t===t&&v.i>0).map(v=>v.paths[xy].scores[k-2]))
        const v=upper(q,H,arms[i],k,bound+1)
        result.push([t,i,xy,k,+v.exceeds,v.visited,bound])
      }
    }
    console.error(t,i,result.filter(x=>x[4]).length,result.length)
  }
  console.log(JSON.stringify(result))
}

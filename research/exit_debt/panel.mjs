// Earlier arrival vs four visible digs within the six known sources.
import {lines} from '../separate/archive.mjs'
import {matrix,lock} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {distance,spawn} from '../lifeline/floor.mjs'
import {replay} from '../attainable/motion.mjs'
import assert from 'node:assert/strict'
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
function survey(o){
  const {a:A,g:G,H,q,r:R,rem}=matrix(o)
  const memo=new Map(),path=[],proofs=[]
  function can(v,upper){
    const {a,g,h,f,y,swap}=v
    const key=[upper,g,h,f.p,f.r,f.x,y,...a].join()
    if(!memo.has(key))memo.set(key,distance(a,g,h,f,y,upper))
    return memo.get(key)+Number(swap)<=(upper?1e6:40)
  }
  function exists(goal,spare,i=0,early=0,upper=false){
    function dfs(a,g,r,t,d){
      if(d===goal)return true
      const x=H[d],left=(Array.isArray(early)?early[d]:d<i?early:spare)-(t-d)
      if(left<0||!left&&(a[0]>>x&1))return false
      if(left===1&&(a[0]>>x&1)){
        let m=0
        for(const row of a){
          if(!(row>>x&1))break
          for(let b=1023^row;b;b&=b-1)if(++m>4)return false
        }
      }
      const cur=q[t]
      if(!spawn(a,g,x,cur))return false
      for(const p of cur===r?[cur]:[cur,r]){
        if(!spawn(a,g,x,p))continue
        for(let y=-1;y<=(left?a.length:-1);y++){
          if(y>0&&left===1&&(a[0]>>x&1))break
          for(const f of y<0?digs[p][x]:forms[p]){
            const b=lock(a,g,x,f,y,rem-d)
            if(!b)continue
            const v={a,g,h:x,f,y,swap:cur!==p}
            path[t]=v
            if(dfs(b[0],b[1],cur===p?r:cur,t+1,d+(y<0))&&can(v,upper)){
              if(d+(y<0)===goal)path.length=t+1
              return true
            }
          }
        }
      }
      return false
    }
    if(!dfs(A,G,R,0,0))return false
    if(!upper){
      const route=path.map(({f,y})=>[types.indexOf(f.p),f.r,f.x,y])
      const {steps}=replay(o,'',route,false)
      assert(steps)
      const keys=steps.map(s=>s.keys)
      assert(keys.every(s=>s.length<=40))
      proofs.push([goal,spare,i,early,keys])
    }
    return true
  }
  function price(upper){
    let s=0
    while(s<=2&&!exists(4,s,0,0,upper))s++
    if(s===3)return [s]
    const result=[s]
    for(const i of [1,2,3]){
      let a=0
      while(a<s&&!exists(i,a,0,0,upper))a++
      let b=a
      while(b<s&&!exists(4,s,i,b,upper))b++
      result.push(a,b)
    }
    const e=[result[1],result[3],result[5],s]
    // A route with all three pairwise minima need not exist.
    if(result[1]===result[2]&&result[3]===result[4]&&result[5]===result[6]){
      const trivial=e.every(x=>x===s)||s===0
      result.push(Number(trivial||exists(4,s,-1,e,upper)))
    }else result.push(0)
    // All pairs of earliest milestones? With two preparations,
    // only the last zero and the last one still need a joint test.
    if(!result[7]&&result[1]===result[2]&&result[3]===result[4]&&result[5]===result[6]){
      const a=e.lastIndexOf(0)+1,b=e.lastIndexOf(1)+1
      assert(a>0&&a<b&&b<4)
      result.push(Number(exists(b,1,a,0,upper)))
    }
    if(s===2){
      const best=[result[2],result[4],result[6],s]
      // If both maxima are nontrivial, can they be realized together?
      let width=1
      if(best.includes(0)&&best.includes(1)){
        const same=e.every((x,i)=>x===best[i])
        if(!(same?result[7]:exists(4,s,-1,best,upper)))width=2
      }
      result.push(width)
    }
    return result
  }
  const lo=price(false),hi=price(true)
  return {lo,hi,proofs}
}
for(let game=Number(process.argv[2]);game<Number(process.argv[3]);game++){
  for(const {observation:o} of lines('../return_path/blind/'+String(game).padStart(2,'0')+'.jsonl.gz')){
    if(o?.hold&&o.garbage_rows>=4)console.log(JSON.stringify({game,t:o.locked,...survey(o)}))
  }
}

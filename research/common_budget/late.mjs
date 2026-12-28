// Offline reconstruction from each saved five-lock node. Do not use
// these tables in timed search. Masks index complete ordered bag words.
import assert from 'node:assert/strict'
import {gunzipSync,gzipSync} from 'node:zlib'
import {readFileSync,writeFileSync} from 'node:fs'
import {solver} from '../physical_sharing/reverse.mjs'
import {supply} from '../dig_language/supply.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,place,open} from '../first_split/engine.mjs'
import {count} from '../one_more_dig/matrix.mjs'

const pieces=[...types]
const digs=Array.from({length:10},(_,h)=>pieces.map(p=>forms[p].filter(f=>f.rows[0]===1<<h)))
const rows=readFileSync('research/horizon_reversal/evidence/panels.jsonl','utf8').trim().split('\n').map(JSON.parse)
const archive=gunzipSync(readFileSync('research/conditional_covers/evidence/graphs.jsonl.gz'))
  .toString().trim().split('\n').map(JSON.parse)
const zero=[0n,0n,0n,0n]
let calls=0,leaves=0

function rebuild(r,a){
  const {all,seen,current}=supply(r.mask)
  const {query}=solver()
  const H=[...r.h].map(Number)
  const used=new Int8Array(7)
  let levels
  function walk(board,g,d,i,incoming){
    calls++
    if(i===6||d===9)return zero
    const h=H[d],left=d-3-i
    let need=0
    for(let j=0;board[j]>>h&1;j++){
      need+=10-count[board[j]]
      if(need>4*left)return zero
    }
    const out=zero.slice()
    const must=left===1&&(board[0]>>h&1)
    for(let p=0;p<7;p++)if(!spawn(board,g,h,pieces[p]))incoming&=~current[i][p]
    for(let p=0;p<7;p++){
      const words=incoming&seen[i][p][used[p]+1]
      if(!words||!spawn(board,g,h,pieces[p]))continue
      used[p]++
      for(let y=-1;y<=(must?0:left?board.length:-1);y++)
      for(const f of y<0?digs[h][p]:forms[pieces[p]]){
        if(must&&y===0&&(board[0]^f.rows[0])!==1023)continue
        const next=place(board,g,h,f,y)
        if(!next)continue
        let allowed=words
        if(!open(board,g,f,y)){
          const n=query(board,g,h,f,y)
          if(n>40)continue
          if(n===40)allowed&=current[i][p]
          if(!allowed)continue
        }
        const done=d+Number(y<0)
        if(done>d&&done>=6){
          const k=done-6
          out[k]|=allowed
          // Early completion is an admissible common prefix at all
          // later commitment depths. At depth zero use the root union.
          for(let s=i+1;s<=k+2;s++)levels[k][s-1].add(allowed)
        }
        const later=walk(next[0],next[1],done,i+1,allowed)
        for(let k=0;k<4;k++)out[k]|=later[k]
      }
      used[p]--
    }
    if(i)for(let k=Math.max(0,i-2);k<4;k++)if(out[k])levels[k][i-1].add(out[k])
    return out
  }
  return a.physical[5].map((state,index)=>{
    const [g,t,d,held,bag,...cap]=state.split('/')
    assert(+t===5&&+bag===r.mask)
    used.fill(0)
    used[types.indexOf(held)]=-1
    levels=zero.map((_,k)=>Array.from({length:k+2},()=>new Set()))
    const result=walk(cap.map(Number),+g,+d,0,all)
    leaves++
    assert.deepEqual(result.map(m=>m.toString(16)),a.term[index])
    return levels.map((chain,k)=>chain.map(layer=>{
      const maximal=[...layer].filter(m=>![...layer].some(n=>m!==n&&(m&n)===m))
      assert.equal(maximal.reduce((a,b)=>a|b,0n),result[k])
      return maximal.map(m=>m.toString(16))
    }))
  })
}
const lines=rows.map((r,i)=>JSON.stringify(rebuild(r,archive[i]))+'\n').join('')
const path=new URL('evidence/late.jsonl.gz',import.meta.url)
if(process.argv[2]==='--save')writeFileSync(path,gzipSync(lines,{level:9}),{flag:'wx'})
else assert(gunzipSync(readFileSync(path)).toString()===lines)
console.log({leaves,calls,bytes:lines.length})

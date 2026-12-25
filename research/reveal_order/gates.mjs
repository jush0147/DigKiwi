// Evaluate a placement with static rotations, shifts and unlimited full drops.
// If necessary add single-cell descents, a superset of the timing model.
import {compact} from './compact.mjs'
import {cells,spawn,move,fall,predict} from '../../deploy/physics.mjs'
import {spawn as launch} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {createInterface} from 'node:readline'
import assert from 'node:assert/strict'
const [binary,input,panel]=process.argv.slice(2)
const initial=JSON.parse(readFileSync(panel,'utf8'))
const proc=launch(binary,[input],{stdio:['pipe','pipe','inherit']})
const done=new Promise(resolve=>proc.on('close',resolve))
const types='IOTSZJL'
function key(pts){return pts.map(([y,x])=>10*y+x).sort((a,b)=>a-b).join(',')}
let histories,cache
function test(board,token) {
  const [p,r,x,y]=token.split(',').map(Number),piece=types[p]
  const code=token+' '+board.garbage_rows+' '+board.rows.join(',')
  if(cache.has(code))return cache.get(code)
  let start
  try{start=spawn(board.rows,piece)}
  catch(e){assert.match(e.message,/obstructed spawn/);return {level:0}}
  const pts=cells({...start,r})
  const dx=x-Math.min(...pts.map(c=>c[1]))
  const dy=y+board.garbage_rows-Math.min(...pts.map(c=>c[0]))
  const target=key(pts.map(([i,j])=>[i+dy,j+dx]))
  if(pts.some(([i])=>i+dy>=20))return {level:0}
  function straight(){
    let q=start
    try{
      if(r)q=move(board,q,['','CW','Rot180','CCW'][r])
      for(let j=0;j<Math.abs(dx);j++)q=move(board,q,dx<0?'Left':'Right')
      const landed=move(board,q,'HD')
      if(key(cells(landed))===target)return landed
    }catch(e){assert.match(e.message,/blocked/)}
  }
  function seek(free){
    if(!process.env.ORDER_DEPLOY_SEARCH)return compact(board.rows,start,r,x,y+board.garbage_rows,free)
    const todo=[start],seen=new Set()
    for(const a of todo){
      const id=4*(32*(a.y+4)+(a.x+5))+a.r
      if(seen.has(id))continue
      seen.add(id)
      const landed=move(board,a,'HD')
      if(key(cells(landed))===target)return landed
      if(free){
        const down=fall(board.rows,a)
        if(down)todo.push(down)
      }else todo.push(landed)
      for(const k of ['Left','Right','CW','CCW','Rot180']){
        try{todo.push(move(board,a,k))}catch(e){assert.match(e.message,/blocked/)}
      }
    }
  }
  let landing=straight()??seek(false)
  const level=landing?2:(landing=seek(true))?1:0
  let next
  if(landing){
    let v
    try{v=predict(board,landing)}
    catch(e){assert.match(e.message,/would cross deadline/);return {level:0}}
    const rows=v.expected
    assert.equal(v.digs,+(y===-1))
    for(let i=v.refill-1;i>=0;i--)rows[i]=rows[i+1]===1022?1021:1022
    next={rows,garbage_rows:v.garbage_rows,remaining:v.remaining,locked:v.locked}
  }
  const result={level,next}
  cache.set(code,result)
  return result
}
for await(const row of createInterface({input:proc.stdout})){
  if(row.startsWith('@')){
    const [,i,t]=row.split(' ')
    histories=new Map([['',{next:initial[i+','+t]}]])
    cache=new Map()
  }
  if(!row.startsWith('?')){console.log(row);continue}
  const path=row.slice(2),end=path.lastIndexOf(' ')
  if(!histories.has(path)){
    const board=histories.get(end<0?'':path.slice(0,end)).next
    histories.set(path,test(board,path.slice(end+1)))
  }
  proc.stdin.write(histories.get(path).level+'\n')
}
assert.equal(await done,0)

// All positive certificates. Check the timing of each branch and reconstruct
// actual input sequences from the shape, rather than trusting the row index.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {spawn,move,cells,predict,afterHold} from '../../deploy/physics.mjs'

const {observation:initial,counts,routes}=JSON.parse(readFileSync(process.argv[2]))
const pieces='IOTSZJL'
let keys=0,locks=0,paths=0
for(const [study,group] of Object.entries(routes)){
  const goal=Number(study[1])
  const policy=new Map()
  const n=Object.keys(group).length
  assert.equal(n,counts[study+'_relaxed'].upper)
  assert.equal(n,counts[study+'_direct'].public)
  for(const [word,actions] of Object.entries(group)) {
    paths++
    assert.equal(word.length,goal-4)
    assert.equal(new Set(word).size,word.length)
    let o=initial
    const tail=word+[...pieces].filter(p=>!word.includes(p)).join('')+pieces
    for(const [t,token] of actions.entries()) {
      const visible=t+"-"+word.slice(0,t)
      if(policy.has(visible))assert.deepEqual(policy.get(visible),token)
      policy.set(visible,token)
      const [piece,x,y,masks]=token
      assert.equal(o.next.length,5)
      if(t===0)assert.equal(piece,study[0])
      const swap=piece!==o.current
      let p=spawn(o.rows,o.current)
      function press(k) {p=move(o,p,k);keys++}
      if(swap)press('Hold')
      assert.equal(p.piece,piece)
      function shape(pos){
        const b=cells(pos), floor=Math.min(...b.map(v=>v[0])),left=Math.min(...b.map(v=>v[1]))
        const out=[]
        for(const [i,j] of b)out[i-floor]=(out[i-floor]??0)|(1<<(j-left+x))
        return out
      }
      const r=[0,1,2,3].find(r=>JSON.stringify(shape({...p,r}))===JSON.stringify(masks))
      assert.notEqual(r,undefined)
      if(r)press(['','CW','Rot180','CCW'][r])
      const dx=x-Math.min(...cells(p).map(v=>v[1]))
      for(let j=0;j<Math.abs(dx);j++) press(dx>0?'Right':'Left')
      press('HD')
      locks++
      assert.equal(Math.min(...cells(p).map(v=>v[0])),o.garbage_rows+y)
      assert.equal(Math.min(...cells(p).map(v=>v[1])),x)
      const {hold,queue}=afterHold(o,swap)
      const v=predict(o,p)
      assert.equal(v.digs,Number(y===-1))
      const rows=v.expected
      for(let j=v.refill-1;j>=0;j--)rows[j]=rows[j+1]===1022?1021:1022
      o={hold,current:queue[0],next:[...queue.slice(1),tail[t]],locked:v.locked,remaining:v.remaining,
         rows,garbage_rows:v.garbage_rows}
    }
    assert.equal(initial.remaining-o.remaining,goal)
    assert(actions.length<=goal+2)
  }
}
console.log(JSON.stringify({paths,locks,keys},null,2))

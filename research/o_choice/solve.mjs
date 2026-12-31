// One visible preparation. The seventh source is revealed after lock one.
import assert from 'node:assert/strict'
import {matrix,lock,normalize} from '../exit_control/paths.mjs'
import {types,forms} from '../last_source/solver.mjs'
import {spawn,distance} from '../lifeline/floor.mjs'
import {lines} from '../separate/archive.mjs'
const bit=p=>1<<types.indexOf(p)
const mask=s=>[...s].reduce((z,p)=>z|bit(p),0)
const pop=Array.from({length:128},(_,i)=>i.toString(2).split('1').length-1)
const digs=Object.fromEntries([...types].map(p=>[p,Array.from({length:10},(_,h)=>forms[p].filter(f=>f.rows[0]===1<<h))]))
const key=(f,y)=>[types.indexOf(f.p),f.r,f.x,y].join('/')
export const kind=id=>id.startsWith('1/')?'O':id.endsWith('/-1')?'D':'P'
const add=(m,k,v)=>m[k]=(m[k]||0)|v
const best=m=>Math.max(0,...Object.values(m).map(x=>pop[x]))
const union=m=>Object.values(m).reduce((x,y)=>x|y,0)
export function solve(o,{upper=false,witness=false}={}){
  if(!o.hold||o.garbage_rows<5||(o.hold==='O')===(o.current==='O'))return
  const {a:A,g:G,H,q,r:R,rem,pool}=matrix(o),all=mask(pool),X=R==='O'?q[0]:R
  const memo=new Map(),path=[],proofs={},moves={}
  let nodes=0
  function can(a,g,h,f,y,swap){
    const k=[g,h,...a,key(f,y)].join()
    if(!memo.has(k))memo.set(k,distance(a,g,h,f,y,upper))
    return memo.get(k)+Number(swap)<=(upper?100000:40)
  }
  function record(t,d,r,bits){
    const m=moves[path[0].id]
    if(!bits)return
    for(const u of path)if(!u.ghost&&!(u.valid??=can(u.a,u.g,u.h,u.f,u.y,u.swap)))return
    const second=path[1].id
    if(d===5)m.five=1
    else {
      add(m.next,second,bits)
      m.six|=bits
    }
    if(witness){
      const id=[d,path[0].id,second].join(':')
      const proof=proofs[id]??={}
      for(const p of pool)if(bits&bit(p))proof[p]??=path.map(u=>u.id)
    }
  }
  function visit(a,g,r,t,d){
    nodes++
    if(d===5||d===6){
      record(t,d,r,all)
      if(d===6||G===5)return
    }
    const h=H[d],cur=q[t],spare=t===d
    if(!spare&&a[0]>>h&1)return
    const last=t===6
    if(!last&&!spawn(a,g,h,cur))return
    // Once only a single dig remains, combine all possible draws.
    const choices=last?new Set(r+pool):new Set([cur,r])
    for(const p of choices){
      if(!spawn(a,g,h,p))continue
      for(let y=-1;y<=(spare?a.length:-1);y++){
        if(y>=0&&a[0]>>h&1&&y>0)break
        for(const f of y<0?digs[p][h]:forms[p]){
          if(y===0&&a[0]>>h&1&&(a[0]^f.rows[0])!==1023&&t!==0)continue
          const b=lock(a,g,h,f,y,rem-d)
          if(!b)continue
          const id=key(f,y),swap=p!==cur
          if(t===0){
            if(!can(a,g,h,f,y,swap))continue
            moves[id]={five:0,six:0,next:{}}
          }
          const v={a,g,h,f,y,id,swap}
          path.push(v)
          if(last){
            assert(d===5&&y===-1)
            let bits=0
            for(const z of pool)
              if((z===p||p===r)&&spawn(a,g,h,z)&&can(a,g,h,f,y,p!==z)) bits|=bit(z)
            v.valid=true
            record(t+1,d+1,null,bits)
          }else visit(...b,swap?cur:r,t+1,d+Number(y<0))
          path.pop()
        }
      }
    }
  }
  if(!digs[X][H[0]].some(f=>lock(A,G,H[0],f,-1,rem)&&can(A,G,H[0],f,-1,X!==q[0])))return
  visit(A,G,R,0,0)
  assert(Object.keys(moves).some(id=>kind(id)==='D'))
  assert(Object.keys(moves).some(id=>kind(id)==='O'))
  // Consume the O and the source index while leaving geometry and height alone.
  // This artificial branch is never offered to the player.
  const ghost=moves.pass={five:0,six:0,next:{}}
  path.push({id:'pass',ghost:true})
  visit(A,G,X,1,0)
  path.pop()
  const entries=Object.entries(moves).filter(([id])=>id!=='pass')
  const score={}
  for(const k of 'ODP'){
    const a=entries.filter(([id])=>kind(id)===k)
    score[k]={choices:a.length,five:a.some(([,m])=>m.five)?1:0,six:best(a.map(([,m])=>m.six)),union:union(a.map(([,m])=>m.six)),
              pair:Math.max(0,...a.map(([,m])=>best(m.next)))}
  }
  const same=entries.filter(([id])=>kind(id)==='O').map(([,m])=>union(Object.fromEntries(Object.entries(m.next).filter(([k])=>types[k.split('/')[0]]===X))))
  return {X,pool,score,same:best(same),ghost:pop[ghost.six],ghost5:ghost.five,nodes,moves,proofs}
}

export function *panel(first=0,end=64){
  for(let game=first;game<end;game++){
    for(const row of lines('../return_path/blind/'+String(game).padStart(2,'0')+'.jsonl.gz')){
      const {observation:o,decision,mask:bits}=row
      if(!o)continue
      if(o.hold)assert.equal(bits,mask(matrix(o).pool))
      yield {game,t:o.locked,o,decision}
    }
  }
}
export {normalize,pop,mask}

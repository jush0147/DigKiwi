// Boolean reachability under the 40-key model. Call only after spawn and
// static landing checks. A proof may cover both Hold choices at once.
import {types,forms} from '../last_source/solver.mjs'
import {distance} from '../first_split/engine.mjs'
import rules from '../../support/guideline.json' with {type:'json'}

const top=15 // g >= 3, g + cap height <= raw spawn pivot
const stride=64
const index=(b,r,x)=>(b+1)*stride+r*16+x

// Enumerate *forward* kicks once. Keep earlier tests on each inverse edge.
// b is the lowest occupied row relative to the first ordinary row.
export function compile(p){
  const m=rules.minos[p],rot=[],poses=[],targets=new Map()
  let cells=m.coords
  for(let r=0;r<4;r++){
    const lo=Math.min(...cells.map(c=>c[0])),left=Math.min(...cells.map(c=>c[1]))
    const rows=[]
    for(const [y,x] of cells)rows[y-lo]|=1<<(x-left)
    const w=Math.max(...cells.map(c=>c[1]))-left+1
    rot.push({lo,left})
    for(let x=0;x<=10-w;x++){
      const shape=rows.join('.')+'/'+x
      if(!targets.has(shape))targets.set(shape,[])
      targets.get(shape).push(index(-1,r,x))
      const start=m.spawn[1]+left
      for(let b=-1;b<=top+8;b++){
        const id=index(b,r,x)
        poses[id]={id,b,x,r,rows:rows.map(k=>k<<x),pred:[],
          dx:x-start,entry:Number(r!==0)+Math.abs(start-x)+1} // turn, taps, SD
      }
    }
    cells=cells.map(([y,x])=>[m.width-1-x,y])
  }
  function get(b,r,x){
    return x<0||x>9?undefined:poses[index(b,r,x)]
  }
  for(const s of poses){
    if(!s||s.b>top+4)continue
    const {r,x,b}=s
    for(const dx of [-1,1])get(b,r,x+dx)?.pred.push({s,earlier:[],key:dx<0?'Left':'Right'})
    for(const k of [1,3,2]){
      const t=(r+k)%4
      const kicks=p==='O'?[[0,0]]:k===2?[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]:
          m.kicks[(k===1?'>':'<')+t]
      const earlier=[]
      for(const [dy,dx] of kicks){
        const dest=get(b+dy+rot[t].lo-rot[r].lo,t,x+dx+rot[t].left-rot[r].left)
        if(!dest)continue
        dest.pred.push({s,earlier:earlier.slice(),key:['','CW','Rot180','CCW'][k]})
        earlier.push(dest)
      }
    }
  }
  const goals=new Map()
  for(const f of forms[p])goals.set(f,targets.get(f.shape+'/'+f.x))
  return {poses,goals}
}
let tables
export function prepare(){
  tables??=Object.fromEntries([...types].map(p=>[p,compile(p)]))
}

// A successful collision proof needs one blocking cell. A vacancy proof
// needs every cell inside the variable cap. The hole is part of the key.
export function fits(a,h,s){
  if(!s)return false
  for(let i=0;i<s.rows.length;i++){
    const y=s.b+i
    if(s.rows[i]&(y<0?1023^(1<<h):a[y]))return false
  }
  return true
}
function block(a,h,s,mask){
  if(!s)return
  for(let i=0;i<s.rows.length;i++){
    const y=s.b+i
    const overlap=s.rows[i]&(y<0?1023^(1<<h):a[y])
    if(overlap){
      if(y>=0)mask[y]|=overlap&-overlap
      return
    }
  }
  throw Error('missing blocker')
}
function vacant(s,mask){
  for(let i=0;i<s.rows.length;i++){
    const y=s.b+i
    if(y>=0&&y<top)mask[y]|=s.rows[i]
  }
}

function straight(a,s){
  for(let i=0;i<s.rows.length;i++)
    for(let j=Math.max(0,s.b+i+1);j<a.length;j++)
      if(a[j]&s.rows[i])return false
  return true
}

// Reverse traversal finds a short witness or proves closure. A high exit
// or a long witness without a short one sends the query to the original BFS.
export function solver({reuse=32,witness=null}={}){
  prepare()
  const stats={asked:0,digs:0,high:0,cut:0,states:0,yes:0,no:0,hitYes:0,hitNo:0,
    different:0,crossHeight:0,scanned:0,yesCells:0,noCells:0}
  const cache=new Map()
  const n=(top+2)*stride
  const seen=new Uint32Array(n),queue=new Int32Array(n),depth=new Int16Array(n)
  const after=new Int32Array(n),via=Array(n)
  const mask=new Uint16Array(top)
  let stamp=0

  function solve(a,g,h,f,y){
    stats.asked++
    if(y===-1)stats.digs++
    if(g<3||g>9||g+a.length>rules.minos[f.p].spawn[0]){stats.high++;return distance(a,g,h,f,y,false)}
    const {poses,goals}=tables[f.p]
    const ids=goals.get(f)
    if(!ids)throw Error('use canonical forms')
    const key=ids[0]*200+(y+1)*10+h+types.indexOf(f.p)*20000
    let list
    if(reuse){
      list=cache.get(key)
      if(!list)cache.set(key,list=[])
      lookup:for(let i=0;i<list.length;i++){
        stats.scanned++
        const proof=list[i]
        if(g+proof.highest>=19)continue
        for(let j=0;j<proof.bits.length;j++)
          if(((a[j]^proof.a[j])&proof.bits[j])!==0)continue lookup
        if(i){list[i]=list[0];list[0]=proof}
        if(proof.answer===Infinity)stats.hitNo++
        else stats.hitYes++
        if(g!==proof.g)stats.crossHeight++
        if(witness&&proof.path)witness(a,g,h,f,y,proof.path,proof)
        if(a.length!==proof.a.length||a.some((v,k)=>v!==proof.a[k]))stats.different++
        return proof.answer
      }
      mask.fill(0)
    }
    function save(answer,highest,id=-1){
      if(reuse){
        let len=top
        while(len&&!mask[len-1])len--
        const bits=mask.slice(0,len)
        for(let i=0;i<len;i++)for(let v=bits[i];v;v&=v-1){if(id<0)stats.noCells++;else stats.yesCells++}
        if(list.length>=reuse)list.pop()
        const proof={a,g,answer,highest,bits}
        if(witness&&id>=0){
          const {dx,r}=poses[id]
          const path=r?[['','CW','Rot180','CCW'][r]]:[]
          path.push(...Array(Math.abs(dx)).fill(dx<0?'Left':'Right'),'SD')
          for(let k=id;after[k]!==-1;k=after[k])path.push(via[k]?.key??'SD')
          path.push('HD')
          if(path.length!==answer)throw Error('length mismatch')
          proof.path=path
          witness(a,g,h,f,y,path,proof)
        }
        list.unshift(proof)
      }
      return answer
    }
    let end=0,cut=false,highest=-1
    if(++stamp===0xffffffff){stamp=1;seen.fill(0)}
    function enqueue(id,d,dest,edge){
      if(id>=n){cut=true;return}
      seen[id]=stamp
      queue[end++]=id
      depth[id]=d
      if(reuse){after[id]=dest;via[id]=edge}
    }
    // HD at the target. A prior SD followed by HD covers the entire
    // vertical ray as well, at the expense of at most one extra key.
    for(const root of ids)enqueue(root+(y+1)*stride,1,-1,null)
    for(let j=0;j<end;j++){
      const id=queue[j],s=poses[id],d=depth[id],down=poses[id-stride]
      stats.states++
      highest=Math.max(highest,s.b)
      if(fits(a,h,down)){
        if(reuse)vacant(down,mask) // no SD can end here
      }else{
        if(d+s.entry<=39&&straight(a,s)){
          stats.yes++
          if(reuse){
            mask.fill(0)
            for(let k=id;k!==-1;k=after[k]){
              vacant(poses[k],mask)
              if(after[k]===-1)break
              if(via[k]){
                for(const prev of via[k].earlier)block(a,h,prev,mask)
              }else{
                for(let t=k-stride;t>after[k];t-=stride)vacant(poses[t],mask)
                block(a,h,poses[after[k]-stride],mask)
              }
            }
            block(a,h,down,mask)
            // Include currently empty space up to the maximum allowed cap.
            for(let k=id+stride;poses[k].b<top;k+=stride)vacant(poses[k],mask)
          }
          return save(d+s.entry,-1,id)
        }
        for(let k=id+stride;;k+=stride){
          if(!fits(a,h,poses[k])){
            if(reuse)block(a,h,poses[k],mask)
            break
          }
          if(k>=n){cut=true;break}
          if(seen[k]!==stamp)enqueue(k,d+1,id,null)
        }
      }
      edges:for(const e of s.pred){
        const k=e.s.id
        if(seen[k]===stamp)continue
        if(!fits(a,h,e.s)){
          if(reuse)block(a,h,e.s,mask)
          continue
        }
        for(const prev of e.earlier)if(fits(a,h,prev)){
          if(reuse)vacant(prev,mask)
          continue edges
        }
        enqueue(k,d+1,id,e)
      }
    }
    if(cut||g+highest>=19){
      stats.cut++
      return distance(a,g,h,f,y,false)
    }
    stats.no++
    return save(Infinity,highest)
  }

  return {query:solve,stats}
}

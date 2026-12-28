// A reduced ordered Boolean decision diagram. A variable being high
// means "require this event". Terminals 0/1 mean failure false/true.
import assert from 'node:assert/strict'

export const bit=i=>1n<<BigInt(i)
export function improve(map,key,q){
  if(!key)return
  const old=map.get(key)
  if(!old||old.length>q.length)map.set(key,q)
}

export function diagram(){
  const level=[Infinity,Infinity],lo=[],hi=[]
  const intern=new Map(),cache=[new Map(),new Map()]
  function make(v,a,b){
    if(a===b)return a
    const k=v+'/'+a+'/'+b
    if(intern.has(k))return intern.get(k)
    const i=level.length
    level.push(v)
    lo[i]=a
    hi[i]=b
    intern.set(k,i)
    return i
  }
  function clause(vars){
    let p=0
    for(let i=vars.length-1;i>=0;i--)p=make(vars[i],p,1)
    return p
  }
  // op=0 for OR and 1 for AND. Use an explicit evaluation stack
  // to allow thousands of requested events per observation block.
  function merge(op,x,y){
    const m=cache[op],todo=[[x,y]]
    let value=0
    while(todo.length){
      const row=todo.at(-1)
      const [a,b]=row
      if(row.length===2){
        if(a===b||b===op)value=a
        else if(a===op)value=b
        else if(a===1-op||b===1-op)value=1-op
        else{
          const id=a<b?a+'/'+b:b+'/'+a
          if(m.has(id))value=m.get(id)
          else{
            const v=Math.min(level[a],level[b])
            row.push(id,v)
            todo.push([level[a]===v?lo[a]:a,level[b]===v?lo[b]:b])
            continue
          }
        }
      }else if(row.length===4){
        const v=row[3]
        row.push(value)
        todo.push([level[a]===v?hi[a]:a,level[b]===v?hi[b]:b])
        continue
      }else{
        value=make(row[3],row[4],value)
        m.set(row[2],value)
      }
      todo.pop()
    }
    return value
  }

  // Walk all failure functions together. At each reachable vector
  // retain a shortest set of requirements, one per distinct mask.
  function images(start){
    const buckets=new Map(),out=new Map()
    let clusters=0
    function put(a,prev){
      const v=Math.min(...a.map(i=>level[i]))
      if(v===Infinity){
        let mask=0n
        for(const [j,n]of a.entries())if(!n)mask|=bit(j)
        improve(out,mask,prev)
      }else{
        if(!buckets.has(v))buckets.set(v,new Map())
        const m=buckets.get(v),k=a.join('.')
        if(!m.has(k)||m.get(k).prev.length>prev.length)m.set(k,{a,prev})
      }
    }
    put(start,[])
    // Every edge increases the level.
    for(const v of [...new Set(level.slice(2))].sort((a,b)=>a-b)){
      if(!buckets.has(v))continue
      for(const {a,prev}of buckets.get(v).values()){
        clusters++
        put(a.map(n=>level[n]===v?lo[n]:n),prev)
        put(a.map(n=>level[n]===v?hi[n]:n),prev.concat(v))
      }
      buckets.delete(v)
    }
    assert.equal(buckets.size,0)
    return {out,clusters}
  }
  return {clause,merge,images,size:()=>level.length-2}
}

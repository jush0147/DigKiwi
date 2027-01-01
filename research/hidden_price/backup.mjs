import {weight} from './routes.mjs'
const zero={e:0,l:0}
export function pareto(rows){
  rows.sort((a,b)=>b.e-a.e||b.l-a.l)
  let top=-1
  return rows.filter(p=>{
    if(p.l<=top)return false
    top=p.l
    return true
  })
}
function plus(a,b,keep){
  return pareto(a.flatMap(x=>b.map(y=>({e:x.e+y.e,l:x.l+y.l,
      wins:keep?[...(x.wins??[]),...(y.wins??[])]:undefined}))))
}
export function backup({root,bag,L},keep=false,reveal=false){
  const head=new Map()
  // At a node return a table indexed by the history available there.
  function solve(n){
    const table=new Map(),known=n.seen||(reveal&&n.j>0)
    const id=i=>bag[Math.floor(i/10)].slice(0,n.j)+(known?i%10:'?')
    if(n.ends){
      for(const [i,path]of n.ends){
        const w=weight(i%10)
        table.set(id(i),[{e:path.length<L?w:0,l:w,wins:keep?[[i,path]]:undefined}])
      }
      return table
    }
    for(const [k,child]of n.moves){
      const below=solve(child),part=new Map()
      for(const [label,p]of below){
        const prev=label.slice(0,-1).slice(0,n.j)+(known?label.at(-1):'?')
        part.set(prev,plus(part.get(prev)??[zero],p,keep))
      }
      if(!part.size)continue
      if(n===root)head.set(k,{seen:child.seen,points:part.get('?')})
      for(const [key,p]of part)table.set(key,pareto([...(table.get(key)??[]),...p]))
    }
    return table
  }
  const frontier=solve(root).get('?')??[zero]
  return {frontier,head}
}

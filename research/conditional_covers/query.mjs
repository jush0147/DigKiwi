import assert from 'node:assert/strict'

// Exact structural sharing baseline: same terminal vector, then identical
// sets of successor IDs. Counts and scores ignore duplicate arcs.
export function structural(tree){
  const out=[]
  let ids=[]
  for(let t=5;t>=0;t--){
    const index=new Map(),layer=[]
    const next=tree[t].map(node=>{
      const targets=t===5?null:[...new Set(node.actions.map(a=>ids[a.to]))].sort((a,b)=>a-b)
      const key=t===5?node.values.join('/'):targets.join(',')
      if(!index.has(key)){
        index.set(key,layer.length)
        layer.push(t===5?node:{actions:targets.map(to=>({to}))})
      }
      return index.get(key)
    })
    out.unshift(layer)
    ids=next
  }
  return out
}

export function reachable(tree){
  const maps=tree.map(()=>new Map())
  maps[0].set(0,0)
  return tree.map((layer,t)=>{
    const active=[...maps[t].keys()].map(i=>layer[i])
    if(t===5)return active
    const m=maps[t+1]
    return active.map(node=>({actions:node.actions.map(({key,to})=>{
      if(!m.has(to))m.set(to,m.size)
      return {key,to:m.get(to)}
    })}))
  })
}
export const size=tree=>[tree.reduce((n,l)=>n+l.length,0),
  tree.slice(0,5).flat().reduce((n,s)=>n+s.actions.length,0)]

// Pack the terminal depth codes once. Rows with the same depth profile
// can be reused by the raw and quotient solvers.
export function terminals(data){
  const id=new Map(),packed=new Map()
  const n=data.width[0]
  for(const node of data.tree[5]){
    const key=node.values.join('/')
    if(!id.has(key)){
      const row=new Uint8Array(n)
      for(const m of node.values){
        const bits=m.toString(2)
        for(let i=0;i<bits.length;i++)row[i]+=bits.charCodeAt(bits.length-1-i)-48
      }
      id.set(key,row)
    }
    packed.set(node,id.get(key))
  }
  return packed
}

// Values in layer t are stored BEFORE the reveal at that layer, after
// maximizing locally for each possible visible prefix of length t+1.
export function evaluator(tree,data,packed){
  const {sizes,width}=data
  const n=width[0]
  const rows=tree[5].map(node=>packed.get(node))
  const values=tree.map((l,t)=>l.map(()=>new Float64Array(t?n/width[t]:sizes[0])))
  const layers=tree.slice(0,5).map((l,t)=>l.map(s=>s.actions.map(a=>values[t+1][a.to])))
  const scratch=layers.map((l,t)=>new Float64Array(n/width[t+1]))
  function run(pay){
    for(let i=0;i<rows.length;i++){
      const codes=rows[i],out=values[5][i],step=sizes[5]
      for(let j=0,k=0;j<n;k++){
        let s=0
        for(let r=0;r<step;r++,j++)s+=pay[5*j+codes[j]]
        out[k]=s
      }
    }
    for(let t=4;t>=0;t--){
      const step=sizes[t],best=scratch[t]
      for(let i=0;i<layers[t].length;i++){
        const children=layers[t][i],out=values[t][i]
        best.set(children[0])
        for(let a=1;a<children.length;a++){
          const v=children[a]
          for(let j=0;j<v.length;j++)if(v[j]>best[j])best[j]=v[j]
        }
        if(!t)out.set(best)
        else for(let j=0,k=0;j<best.length;k++){
          let s=0
          for(let r=0;r<step;r++,j++)s+=best[j]
          out[k]=s
        }
      }
    }
    return values[0][0]
  }
  return {run,actions:layers[0][0]}
}

// The arbitrary payoffs are test vectors. No real word is given to a policy.
export function utility(n,test){
  const a=new Uint16Array(5*n)
  let x=(test+1)*31991
  for(let j=0;j<n;j++)for(let k=1;k<=4;k++){
    x=(Math.imul(1664525,x)+1013904223)>>>0
    a[5*j+k]=test<4?Number(k>test):test===4?k:a[5*j+k-1]+(x>>>24)
  }
  return a
}

export function check(data,row,reduced,baseline,small,classes,tests=12){
  const packed=terminals(data)
  const {run,actions}=evaluator(data.tree,data,packed)
  const others=[reduced,baseline,small].map(tree=>evaluator(tree,data,packed))
  const complete=evaluator([[{actions:data.tree[0][0].actions.map(a=>({to:classes[1][a.to]}))}],...reduced.slice(1)],data,packed)
  // Always retain the option of querying any original first action.
  const letters=Object.keys(row.rows[0].byU),scores=[]
  for(let test=0;test<tests;test++){
    const pay=utility(data.width[0],test)
    const raw=run(pay)
    for(const fn of others)assert.deepEqual(fn.run(pay),raw)
    assert.deepEqual(complete.run(pay),raw)
    for(let i=0;i<actions.length;i++)assert.deepEqual(complete.actions[i],actions[i])
    if(test<4){
      const prior=row.rows[test]
      const factor=prior?data.width[1]/prior.perU:1
      for(const [j,u]of letters.entries()){
        const expected=prior?.byU[u]
        assert.equal(raw[j],(expected?.top||0)*factor)
        for(const [i,move]of data.tree[0][0].actions.entries())
          assert.equal(actions[i][j],(expected?.actions[move.key]?.[0]||0)*factor)
      }
    }
    scores.push([...raw])
  }
  return scores
}

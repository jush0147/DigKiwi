import rules from '../../support/guideline.json' with { type: 'json' }

// A second motion bound for the paths enumerated by the hand shapes.
// Allow any pose at bottom >= min(stack height,8). No key or height cap.
// Once below this threshold, grant unit gravity and first-valid kicks.
const rotations={}
for (const [p,m] of Object.entries(rules.minos)) {
  const group=rotations[p]=[m.coords]
  while (group.length<4) group.push(group.at(-1).map(([y,x])=>[m.width-1-x,y]))
}
function access(a,h,p,yTarget,wanted) {
  const bound=Math.min(a.length,8)
  if(yTarget>=bound)return true
  const ground=1023^(1<<h), group=rotations[p]
  const foot=group.map(pts=>Math.min(...pts.map(c=>c[0])))
  const seen=new Set(), q=[]
  function add(o,y,x,first=false) {
    for (const [u,v] of group[o]) {
      const r=y+u,c=x+v
      if (r< -1||c<0||c>=10||((r<0?ground:a[r]) & 1<<c)) return false
    }
    const id=[o,y,x].join('/')
    if ((first || y+foot[o]<bound) && !seen.has(id)) {
      q.push([o,y,x])
      seen.add(id)
    }
    return true
  }
  for (let o=0;o<4;o++) for (let x=-3;x<10;x++)
    for (let y=bound-foot[o];y<bound-foot[o]+5;y++) add(o,y,x,true)
  for (const [o,y,x] of q) {
    if (y+foot[o]===yTarget) {
      const rows=[]
      for (const [u,v] of group[o]) rows[u-foot[o]]|=1<<(x+v)
      if (rows.join('.')===wanted.join('.')) return true
    }
    add(o,y-1,x)
    add(o,y,x+1)
    add(o,y,x-1)
    for (const k of [-1,1,2]) {
      const r=(o+4+k)%4
      const tests=p==='O'?[[0,0]]:k===2?[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][o]]:
          rules.minos[p].kicks[(k===1?'>':'<')+r]
      for (const [i,j] of tests) if (add(r,y+i,x+j)) break
    }
  }
  return false
}
function failAt(z,root,path) {
  let a=root.cap.slice(),d=0,t=0
  for(const s of path){
    t++
    const [p,b,...rest]=s.split('/'),m=rest.map(Number),y=Number(b)
    if(!access(a,+z.h[d],p,y,m))return t
    for(let j=0;j<m.length;j++)if(y+j>=0)a[y+j]|=m[j]
    a=a.filter(r=>r!==1023)
    if(y===-1)d++
  }
  return 0
}
// Geometric control for the selected I/T example. Give the player any
// supported placements, even through walls. Unlimited headroom. No SRS.
const art={I:['####'],O:['##','##'],J:['#..','###'],L:['..#','###'],
           S:['.##','##.'],Z:['##.','.##'],T:['.#.','###']}
function variants(shape) {
  let points=[]
  for (const [y,str] of shape.slice().reverse().entries())
    for (const [x,v] of [...str].entries()) if (v==='#') points.push([x,y])
  const rows=new Map()
  for (let k=0;k<4;k++) {
    const w=Math.max(...points.map(([x])=>x))
    const a=[]
    for (const [x,y] of points) a[y]=(a[y]||0)|1<<x
    for (let shift=0;shift+w<10;shift++) {
      const b=a.map(m=>m<<shift)
      rows.set(b.join('.'),b)
    }
    points=points.map(([x,y])=>[y,w-x])
  }
  return [...rows.values()]
}
const drawings=Object.fromEntries(Object.entries(art).map(([p,v])=>[p,variants(v)]))

export function relaxed(z,root,letter) {
  const ready=z.q+letter, trace=[], winners=[]
  let states=0
  function visit(a,d,hold,t) {
    states++
    if (d===4) {
      winners.push(trace.slice(0,t))
      return
    }
    if (t===6 || t-d>2) return
    const floor=1023^(1<<Number(z.h[d]))
    for (const p of new Set([ready[t],hold])) for (const shape of drawings[p]) {
      for (let b=-1;b<=(t-d===2?-1:a.length);b++) {
        if (b<0 && shape[0] !== (1023^floor)) continue
        let collision=false, supported=b<0
        for (let j=0;j<shape.length;j++) {
          const y=b+j
          if (y<0) continue
          if (a[y]&shape[j]) collision=true
          if ((y?a[y-1]:floor)&shape[j]) supported=true
        }
        if (collision||!supported) continue
        const next=a.slice()
        for (let j=0;j<shape.length;j++) if (b+j>=0) next[b+j]|=shape[j]
        trace[t]=[p,b,...shape].join('/')
        visit(next.filter(r=>r!==1023),d+Number(b===-1),p===ready[t]?hold:ready[t],t+1)
      }
    }
  }
  visit(root.cap,0,z.held,0)
  return {states,winners}
}

export function example(z) {
  const results=[...'IOTSZJL'].map(letter=>[letter,relaxed(z,z.opts[0],letter)])
  const cases=Object.fromEntries(results.map(([letter,r])=>[letter,[r.states,r.winners.length]]))
  const profiles=[],valid=[],exclusions={}
  const allowed=results.map(([x,r])=>{const tally=exclusions[x]={};return [x,{winners:r.winners.filter(p=>{const bad=failAt(z,z.opts[0],p); tally[bad]=(tally[bad]||0)+1;return !bad})}]})
  for (const [src,out] of [[results,profiles],[allowed,valid]])
  for(let k=0;k<=6;k++){
    const sets=['I','T'].map(x=>new Set(src.find(([l])=>x===l)[1].winners.map(p=>p.slice(0,k).join(' '))))
    out.push([k,sets[0].size,sets[1].size,[...sets[0]].filter(v=>sets[1].has(v)).length])
  }
  return {cases,profiles,valid,exclusions}
}
// Reuse the independently drawn shapes for the longer deadline audit.
export {drawings,access}

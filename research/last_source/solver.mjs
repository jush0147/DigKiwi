// The public part of a query is the cap, garbage height, top four holes,
// occupied Hold and five known sources. Evaluate seven hypothetical X.
import rules from '../../support/guideline.json' with { type: 'json' }
export const types = 'IOTSZJL'
const ALL = 127
const bit = p => 1 << types.indexOf(p)
const index = x => 31 - Math.clz32(x)
function check(x) { if (!x) throw Error('invariant failed') }
export const mass = a => a.reduce((s,x)=>s+pop[x],0)
const full = 1023
const pop = Array.from({length:1024}, (_,i) => i.toString(2).split('1').length-1)
const offsets = {}, forms = {}
for (const p of types) {
  const {width,coords} = rules.minos[p]
  let cells = coords
  offsets[p] = []
  forms[p] = []
  const seen = new Set()
  for (let r=0;r<4;r++) {
    const y0=Math.min(...cells.map(c=>c[0])), x0=Math.min(...cells.map(c=>c[1]))
    const rows=[]
    for (const [y,x] of cells) rows[y-y0]=(rows[y-y0]||0) | 1<<(x-x0)
    offsets[p].push({cells,y0,x0,shape:rows.join('.')})
    if (!seen.has(rows.join('.'))) {
      seen.add(rows.join('.'))
      const w=Math.max(...cells.map(c=>c[1]))-x0+1
      for (let x=0;x<=10-w;x++) {
        const shifted=rows.map(v=>v<<x)
        forms[p].push({p,r,x,rows:shifted,shape:rows.join('.')})
      }
    }
    cells=cells.map(([y,x])=>[width-1-x,y])
  }
}
check(Object.values(forms).flat().length===162)

function valid(a,g,h,p,r,y,x) {
  for (const [dy,dx] of offsets[p][r].cells) {
    const i=y+dy-g, j=x+dx
    if (j<0||j>=10||i< -1||(i===-1 ? j!==h : (a[i] & 1<<j))) return false
  }
  return true
}
function spawnable(a,g,h,p) {
  return valid(a,g,h,p,0,...rules.minos[p].spawn)
}

// Return minimum keys including HD, excluding optional Hold. The upper
// movement test adds unit descent and drops the key budget.
function keys(a,g,h,f,y,upper) {
  const {p,shape,x}=f
  if (!spawnable(a,g,h,p)) return Infinity
  const [sy,sx]=rules.minos[p].spawn
  const seen=new Set(), todo=[]
  function put(r,v,u,k) {
    if (!valid(a,g,h,p,r,v,u)) return false
    const tag=(v*32+u)*4+r
    if (!seen.has(tag)) { seen.add(tag); todo.push([r,v,u,k]) }
    return true
  }
  put(0,sy,sx,0)
  for (let i=0;i<todo.length;i++) {
    const [r,v,u,k]=todo[i], rot=offsets[p][r]
    let b=v
    while (valid(a,g,h,p,r,b-1,u)) b--
    if (rot.shape===shape && u+rot.x0===x && b+rot.y0===y+g) return k+1
    if (!upper && k===39) continue
    if (b<v) put(r,upper?v-1:b,u,k+1)
    put(r,v,u-1,k+1)
    put(r,v,u+1,k+1)
    for (const turn of [1,3,2]) {
      const z=(r+turn)%4
      const kicks=p==='O' ? [[0,0]] : turn===2 ?
          [[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]] :
          rules.minos[p].kicks[(turn===1?'>':'<')+z]
      for (const [dy,dx] of kicks) if (put(z,v+dy,u+dx,k+1)) break
    }
  }
  return Infinity
}

// Try a grounded shape whose bottom is y relative to the top of the
// garbage. A non-dig may be supported by any part, including above a hole.
function lock(a,g,h,f,y) {
  const b=f.rows
  if (y===-1 && b[0]!==1<<h) return
  if (y+b.length+g>20) return
  let supported=y===-1
  for (let i=(y===-1?1:0);i<b.length;i++) {
    const j=y+i
    if (a[j]&b[i]) return
    if ((j ? a[j-1] : full^(1<<h))&b[i]) supported=true
  }
  if (!supported) return
  const v=a.slice()
  let cleared=false
  for (let i=(y===-1?1:0);i<b.length;i++) {
    const j=y+i
    v[j]=(v[j]||0)|b[i]
    if (v[j]===full) cleared=true
  }
  const c=cleared?v.filter(x=>x!==full):v
  const height=y===-1?Math.max(3,g-1):cleared?g:9
  if (c.length+height<=20) return [c,height]
}

export function solve(z,root,upper=false,only=ALL,delay=0,mode="pace") {
  const cycle=mode!=='pace'
  // A pair [k,r] additionally fixes the first three locks to k digs
  // and r ordinary clears, with four digs and two clears after six.
  const point=Array.isArray(mode)
  const first=point?mode[0]:2
  const split=point||mode==='both'||mode==='timing'
  const H=[...z.h].map(Number)
  check(H.length>=4 && z.q.length===5 && z.held && root.g>=4)
  if (cycle) check(H.length>=5 && root.g>=5)
  const startMass=mass(root.cap)
  let nodes=0, walks=0
  const witness={}, route=[], failed=new Map()
  // At delay 0, X is public before the first of the six placements.
  // At delay k, require one prefix of k placements that preserves every
  // requested letter. At k=6 even the final occupied landing is fixed.
  function visit(a,g,t,d,held,want) {
    nodes++
    const due=split&&t<3?first:4
    const left=(split&&t<3?3-first:2)-t+d, h=H[d]
    check(t<6&&left>=0)
    let need=0
    for (const v of a) {
      if (!(v>>h&1)) break
      need+=10-pop[v]
    }
    if (d<due && need>left*4) return 0
    const id=[g,t,d,held,...a].join(',')
    const absent=failed.get(id)||0
    if (t<delay && (absent&want)) return 0
    want &= ~absent
    if (!want) return 0
    const cur=z.q[t]
    let alive=want
    if (t<5) {
      if (!spawnable(a,g,h,cur)) return 0
    } else {
      check(d===3 || cycle&&d===4)
      for (const p of types) if (alive&bit(p) && !spawnable(a,g,h,p)) alive&=~bit(p)
    }
    let won=0
    // On the sixth lock, try Hold first. One successful landing with
    // the held piece may answer all seven letters in the same traversal.
    const choices=t===5 ? [held,...[...types].filter(p=>p!==held&&alive&bit(p))] :
                  cur===held ? [cur] : [cur,held]
    for (const p of choices) {
      const pool=t===5 && p!==held ? alive&bit(p) : alive
      if (!(pool&~won)) continue
      for (let y=d<due?-1:0;y<=(left?a.length:-1);y++) {
        for (const f of forms[p]) {
          if (!(pool&~won)) break
          const child=lock(a,g,h,f,y)
          if (!child) continue
          route[t]=[types.indexOf(p),f.r,f.x,y]
          const pending=pool&~won, nd=d+Number(y===-1)
          if (cycle && (t===5 || split&&t===2)) {
            if (nd!==due) continue
            const target=point&&t===2?startMass+12-first-10*mode[1]:startMass
            if (mode!=='timing' && mass(child[0])!==target) continue
          }
          const done=cycle?t===5:nd===4
          let good=done?pending:visit(child[0],child[1],t+1,nd,p===cur?held:cur,pending)
          if (!good) continue
          walks++
          const cost=keys(a,g,h,f,y,upper)
          if (!Number.isFinite(cost)) continue
          if (!upper && cost===40) good &= t===5?bit(p):p===cur?ALL:0
          if (!good || (t<delay && good!==want)) continue
          if (done) for (let w=good;w;w&=w-1) witness[types[index(w&-w)]]=route.slice(0,t+1)
          won|=good
          if (won===want) return won
        }
      }
    }
    // With a common-prefix constraint a joint failure need not be a
    // per-letter failure. Cache only after any required shared prefix.
    if (t>=delay) failed.set(id,absent|(want&~won))
    return won
  }
  const mask=visit(root.cap,root.g,0,0,z.held,only)
  for (const p of types) if (!(mask&bit(p))) delete witness[p]
  return {mask,witness,nodes,walks}
}

export {forms}

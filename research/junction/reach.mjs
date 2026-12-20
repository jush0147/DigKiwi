// Find witnesses for moves that cannot be hard dropped directly.
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { spawn, cells, move, fall } from '../../deploy/physics.mjs'
const cases = JSON.parse(readFileSync(process.argv[2]))
const tests = [...new Set(Object.values(cases).flatMap(rows=>rows.flatMap(r=>r[3])))].sort()

function board(cap,h,g) {
  const rows=Array(g-1).fill(1023)
  rows.push(1023 ^ (1<<h))
  while(rows.length<20) {
    rows.push(cap % 1024)
    cap=Math.floor(cap/1024)
  }
  return {rows}
}

function matches(p,mv,g) {
  const a=cells(p)
  const y=Math.min(...a.map(c=>c[0])), x=Math.min(...a.map(c=>c[1]))
  if (x!==+mv[2] || y!==g+(p.piece==='O' ? +mv[1] : -1)) return false
  if (p.piece==='O') return true
  return ('ISZ'.includes(p.piece) ? p.r%2 : p.r)===+mv[1]
}

function search(cap,mv,h,upper) {
  const o=board(cap,h,9), piece=mv[0]
  const todo=[], seen=new Set()
  function add(p,keys) {
    if (!p || p.y>(upper?16:19)) return
    const key=(p.y*24+p.x)*4+p.r
    if (seen.has(key)) return
    seen.add(key)
    todo.push([p,keys])
  }
  // With the top hole at y=8, ordinary rows end at y=13 at most.
  // Every unit fall or kick entering y<=14 crosses origin 15 or 16.
  // Seed the entire band, over-approximating all approaches from above.
  if (upper) {
    for (let y=15;y<=16;y++) for(let r=0;r<4;r++) for(let x=-3;x<10;x++) {
      const p={piece,y,x,r}
      if (cells(p).every(([i,j])=>i>=14 && j>=0 && j<10)) add(p,[])
    }
  } else {
    add(spawn(o.rows,piece),[])
  }
  for (const [p,keys] of todo) {
    if (matches(p,mv,9) && !fall(o.rows,p)) return [...keys,'HD']
    if (upper) add(fall(o.rows,p),[])
    for(const k of ['Left','Right','CW','CCW','Rot180','SD']) {
      try {
        add(move(o,p,k),upper ? [] : [...keys,k])
      } catch { /* blocked translation or rotation */ }
    }
  }
  return null
}

const result={}
for(const t of tests) {
  const [cap,mv,h]=t.split('-')
  const keys=search(+cap,mv,+h,false)
  if(keys) {
    for(let g=1;g<=9;g++) {
      const o=board(+cap,+h,g)
      let p=spawn(o.rows,mv[0])
      for(const k of keys) p=move(o,p,k)
      assert(matches(p,mv,g))
    }
  }
  result[t]=keys??(search(+cap,mv,+h,true)?'unknown':null)
}
console.error(tests.length,Object.values(result).filter(Array.isArray).length,Object.values(result).filter(k=>k==='unknown').length)
console.log(JSON.stringify(result))

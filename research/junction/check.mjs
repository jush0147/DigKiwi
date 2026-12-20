// Independent wall, kick, hold and refill replay using the deployment physics.
// node check.mjs data
import { readFileSync, writeFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { afterHold, cells, move, predict, spawn } from '../../deploy/physics.mjs'
const dir = process.argv[2]
const { openings, stages, policy, reach } = JSON.parse(gunzipSync(readFileSync(dir+'/policy.json.gz')))
const letters = 'IJLOSTZ'
const bridge = 'I19S15Z17J16T20L23'
const bitRow = x => 1023 ^ (1 << Number(x))
const cap = o => {
  const a = o.rows.slice(o.garbage_rows)
  while (a.length && !a.at(-1)) a.pop()
  return a
}
function fixture(g, remaining, tape, holes, start, hold, locked) {
  while (holes.length < remaining) holes += holes.at(-1) === '0' ? '1' : '0'
  assert(!/(.)\1/.test(holes))
  const rows = [...holes.slice(0,g)].reverse().map(bitRow).concat(start)
  while (rows.length < 20) rows.push(0)
  return { holes, tape, index: 0, digs: 0, o: { rows, hold, locked, remaining,
    garbage_rows:g, current:tape[0], next:[...tape.slice(1,6)] } }
}

let locks = 0, turns = 0
function play(f, code, prefix=false, trace=null) {
  const {o} = f, [piece,r,x] = code
  const swap = o.current !== piece
  let p = spawn(o.rows, o.current)
  const keys = []
  function press(k) {
    p = move(o,p,k)
    keys.push(k)
  }
  if (swap) press('Hold')
  assert.equal(p.piece,piece)
  const h = f.holes[f.digs]
  assert.equal(o.rows[o.garbage_rows-1],bitRow(h))
  const m = cap(o).reduceRight((v,row)=>v*1024+row,0)
  const path = prefix ? undefined : reach[m+'-'+code+'-'+(piece==='O'?'0':h)]
  if (path !== undefined) {
    assert(Array.isArray(path))
    for (const k of path) press(k)
    turns++
  } else {
    if (+r && piece !== 'O') press(['','CW','Rot180','CCW'][+r])
    const dx = +x-Math.min(...cells(p).map(c=>c[1]))
    for (let i=0;i<Math.abs(dx);i++) press(dx>0?'Right':'Left')
    press('HD')
  }
  assert.equal(keys.at(-1),'HD')
  assert.equal(Math.min(...cells(p).map(c=>c[1])),+x)
  if (piece !== 'O') assert.equal(p.r,+r)
  else if (!prefix) assert.equal(Math.min(...cells(p).map(c=>c[0]))-o.garbage_rows,+r)
  const v = predict(o,p)
  assert.equal(v.digs,Number(piece !== 'O'))
  f.digs += v.digs
  const {hold,queue} = afterHold(o,swap)
  f.index += 1+Number(swap && !o.hold)
  assert.equal(queue[0],f.tape[f.index])
  const rows = v.expected
  for (let i=0;i<v.refill;i++) rows[i] = bitRow(f.holes[f.digs+v.garbage_rows-1-i])
  f.o = { rows, hold, locked:v.locked, remaining:v.remaining, garbage_rows:v.garbage_rows,
    current:f.tape[f.index], next:[...f.tape.slice(f.index+1,f.index+6)] }
  if (trace) trace.push({observation:o,inputs:keys,move:piece+p.r+x,lines:v.cleared,
    dig:v.digs,cap_after:cap(f.o),garbage_after:v.garbage_rows})
  locks++
  return v.cleared===0
}
function infer(b) {
  const six=b.slice(0,6)
  return six+[...letters].find(x=>!six.includes(x))
}

// Invert the legal Hold transducer independently. Use just the first bag,
// and the fixed O needed if a held first-bag piece comes out on lock 7.
function supplies(order) {
  const bags = []
  function undo(i,hold,suffix) {
    if (i===0) return bags.push(hold+suffix)
    const x=order[i-1]
    undo(i-1,hold,x+suffix)
    undo(i-1,x,hold+suffix)
  }
  undo(6,order[6],'')
  return bags.filter(b=>!['SZ','ZS'].includes(b.slice(0,2)))
}

const selected = new Set(readFileSync(dir+'/minimum.tsv','utf8').trimEnd().split('\n')
  .slice(1).map(line=>line.split('\t')[2]))
const covered = new Set()
let pairs = 0, tests = 0
const first = []
for (const [holes,byOrder] of Object.entries(openings)) {
  const seen = new Set()
  for (const [order,path] of Object.entries(byOrder)) {
    for (const b of supplies(order)) {
      assert.equal(infer(b),b)
      if (seen.has(b)) continue
      seen.add(b)
      if (selected.has(holes)) covered.add(b)
      const f = fixture(9,100,b+'OISZJTL'+letters,holes+'967613',[],null,0)
      for (const code of (path+bridge).match(/.../g)) {
        play(f,code,true)
        if (f.o.locked===7) assert.deepEqual(cap(f.o),[415,31])
      }
      assert.equal(f.digs,12)
      assert.equal(f.o.garbage_rows,3)
      assert.equal(f.index,14)
      assert.equal(f.o.hold,'O')
      assert.deepEqual(cap(f.o),[])
      if (!pairs) first.push(b,holes,path)
      pairs++
    }
  }
}
assert.equal(selected.size,240)
assert.equal(covered.size,4800)
assert.equal(pairs,129120)

// Challenge each compiled action on indistinguishable observations. Before
// a zero-clear O we censor all holes except the current one and past digs.
for (const [j,table] of Object.entries(policy)) {
  const last=+j===14
  for (const [bag,entries] of Object.entries(table)) {
    if (!last) assert.equal(infer(bag),bag)
    const common=new Map()
    for (const [word,path,r] of entries) {
      for (let g=3;g<=(last?4:9);g++) {
        const f=fixture(g,last?4:+j===13?10:30,bag+letters,word,stages[j],'O',13+7*j)
        let revealed=false, prefix='', refill=-1
        for (const code of path.match(/.../g)) {
          const n=revealed?word.length:Math.min(word.length,f.digs+1)
          assert(n<=f.digs+f.o.garbage_rows)
          // Look up an action using only past digs and the visible board.
          const past = word.slice(0,f.digs)
          const exposed = f.o.rows.slice(0,f.o.garbage_rows).reverse()
            .slice(0,n-f.digs).map(row=>Math.log2(1023^row)).join('')
          const observed = past + exposed
          const index = prefix.length
          const candidate = entries.find(([h])=>h.startsWith(observed))
          assert(candidate,JSON.stringify({j,bag,word,observed,prefix}))
          assert.equal(candidate[1].slice(index,index+3),code)
          const context=prefix+'|'+observed
          if (common.has(context)) assert.equal(common.get(context),code)
          common.set(context,code)
          prefix+=code
          if (play(f,code)) {
            revealed=true
            refill=f.digs
          }
        }
        assert.equal(refill,r)
        assert.equal(f.digs,word.length)
        assert.equal(f.index,bag.length)
        assert.equal(f.o.hold,'O')
        assert.deepEqual(cap(f.o),stages[+j+1])
        const after=Math.max(3,(r<0?g:9+r)-word.length)
        assert.equal(f.o.garbage_rows,Math.min(f.o.remaining,after))
        tests++
      }
    }
  }
}

// A continuous 115-lock witness, intentionally selecting examples with
// a mid-drop T rotation. The policy table applies to all certified pairs.
const [bag,h0,m0]=first
const bags=[bag,'OISZJTL']
let holes=h0+'967613', actions=m0+bridge
for(let j=0;j<15;j++) {
  const table=policy[j<12?j%5:j]
  const opts=Object.entries(table).flatMap(([bag,rows])=>rows.map(([h,m])=>[bag,h,m]))
    .filter(([,h])=>h[0]!==holes.at(-1))
  const [b,h,m]=opts.find(([,h])=>h.includes('7') && /^[^7]*[59]/.test(h))??opts[0]
  bags.push(b.length===7?b:b+[...letters].filter(x=>!b.includes(x)).join(''))
  holes+=h
  actions+=m
}
bags.push(letters)
assert(bags.every(b=>[...b].sort().join('')===letters))
const game=fixture(9,100,bags.join(''),holes,[],null,0)
const trace=[{holes,bags}]
for (const code of actions.match(/.../g)) play(game,code,game.o.locked<13,trace)
assert.equal(game.o.locked,115)
assert.equal(game.o.remaining,0)
assert.deepEqual(cap(game.o),[])
assert.equal(game.o.hold,'O')
writeFileSync(dir+'/example.jsonl',trace.map(r=>JSON.stringify(r)).join('\n')+'\n')
console.log(JSON.stringify({pairs,covered:covered.size,tests,locks,soft_drops:turns,
  example: {locks:115, digs:100, keys:trace.slice(1).flatMap(r=>r.inputs).length}},null,2))

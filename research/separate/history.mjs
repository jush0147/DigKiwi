// The old Flux trajectory is only a retrospective diagnostic.
import {lines,flux} from './archive.mjs'
import {actions} from './engine.mjs'
import {matrix,mass,normalize} from '../exit_control/paths.mjs'
import {moves,legal,id} from '../return_path/paths.mjs'
import {filter} from './progress.mjs'
import assert from 'node:assert/strict'

const out=[['game','t','anyGood','canFromPlayed','did','digEither','digPlayed','didDig','mass0','mass2']]
function process(i,game){
  for(const {observation:o,decision}of game){
    if(!o?.hold||o.garbage_rows!==9||o.remaining<12||o.locked>238)continue
    const t=o.locked,z=matrix(o)
    if(z.pool.length<2)continue
    const {first,firstIDs}=actions({z,root:{...z,t:0,d:0}})
    const j=firstIDs.get(normalize(o,decision))
    assert.notEqual(j,undefined)
    const {live}=filter(z,first)
    const dig=first.map(a=>{
      for(const b of moves(z,a))if(b.d&&legal(z,a,b))return true
      return false
    })
    const w=game[t+1]
    const second=[...moves(z,first[j])].find(v=>id(v.step)===normalize(w.observation,w.decision))
    assert(second&&legal(z,first[j],second))
    const next=matrix(game[t+2].observation)
    assert.deepEqual(second.a,next.a)
    assert.equal(second.g,next.g)
    assert.equal(second.d,z.rem-next.rem)
    assert.equal(second.r,next.r)
    const hit=second.d>0&&mass(second.a)<=mass(z.a)
    if(hit)assert(live[j])
    out.push([i,t,...[live.includes(true),live[j],hit,dig.includes(true),dig[j],second.d>0].map(Number),mass(z.a),mass(second.a)])
  }
}
process('Flux159',flux)
const n=out.length
for(let i=0;i<64;i++)process(i,lines('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz'))
assert.equal(out.length-n,3677)
console.log(out.map(a=>a.join(',')).join('\n'))

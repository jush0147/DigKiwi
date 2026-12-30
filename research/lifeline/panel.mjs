import {lines} from '../separate/archive.mjs'
import {matrix,normalize} from '../exit_control/paths.mjs'
import {enumerate,summary} from './routes.mjs'
export function *panel(spare){
  for(let i=0;i<64;i++){
    const game=lines('../return_path/blind/'+String(i).padStart(2,'0')+'.jsonl.gz')
    for(const {observation:o,decision:d}of game){
      if(!o||o.remaining!==o.garbage_rows||o.remaining<5)continue
      const g=o.remaining,L=g+spare
      if(L<=6||L-6>Math.min(matrix(o).pool.length,6))continue
      yield {i,t:o.locked,g,L,wide:normalize(o,d),o}
    }
  }
}
import {plan} from './routes.mjs'
import assert from 'node:assert/strict'
if(import.meta.filename===process.argv[1]){
  for(const n of [0,1]){
    let j=0
    for(const {i,t,g,L,wide,o}of panel(n)){
      const p=enumerate(o,L)
      const s=summary(p)
      const actual=s.first.find(x=>x[0]===wide)?.[1]??0
      assert(s.legal<=s.reachable&&s.legal>=actual&&s.legal===s.common[0])
      console.log(JSON.stringify({i,t,g,L,wide,wideFirst:actual,...s}))
      j++
    }
    console.error(n,j)
  }
}

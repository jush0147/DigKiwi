// Regenerate #441 forward paths directly from each public board.
import {enumerate} from '../cover_stop/paths.mjs'
import {samples} from '../exit_fibers/source.mjs'
import {once} from 'node:events'
const dir=process.argv[2]||'blind'
for(let i=0;i<128;i++)for(const o of samples(i,dir)){
  const a=performance.now()
  const {items,paths}=enumerate(o)
  const elapsed=performance.now()-a
  if(!process.stdout.write(JSON.stringify({i,t:o.locked,items,paths,elapsed})+'\n'))await once(process.stdout,'drain')
}

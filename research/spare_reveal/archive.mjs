// Stream old public windows with a value for early S, in the order in TRIAL.md.
import {samples} from '../exit_fibers/source.mjs'
import {enumerate} from '../cover_stop/paths.mjs'
import {evaluate} from './evaluate.mjs'
import {readFileSync} from 'node:fs'
import {once} from 'node:events'

const sources='cover_stop exit_fibers hidden_price safe_finish after_success third_hole essential_moves exit_map reveal_frontier exit_control return_path last_dig lazy_certificates fast_release'.split(' ')
for(const source of sources){
  const dir='../'+source+'/blind'
  const n=JSON.parse(readFileSync(dir+'/draw.json')).seeds.length
  for(let i=0;i<n;i++)for(const o of samples(i,dir)){
    const result=evaluate(o)
    if(result.best[5]===result.best[6])continue
    const {items}=enumerate(o)
    if(!process.stdout.write(JSON.stringify({source,i,o,result,items})+'\n'))await once(process.stdout,'drain')
  }
}

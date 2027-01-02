// Old panels are only used for discovery, never pooled with new starts.
import {samples} from '../exit_fibers/source.mjs'
import {evaluate} from './evaluate.mjs'
import {existsSync,readFileSync} from 'node:fs'
for(const name of process.argv.slice(2)){
  const dir='../'+name+'/blind'
  const draw=dir+'/draw.json'
  if(!existsSync(draw))throw Error('missing panel '+dir)
  const n=JSON.parse(readFileSync(draw)).seeds.length
  for(let i=0;i<n;i++){
    for(const o of samples(i,dir)){
      const r=evaluate(o),v=r.best
      if(!v[6])continue
      console.log(JSON.stringify({name,i,...r}))
    }
  }
}

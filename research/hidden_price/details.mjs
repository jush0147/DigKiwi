// More detailed tables for one observed conflict. This code is not used by
// either of the frozen policies.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {enumerate} from './routes.mjs'
import {backup} from './backup.mjs'
import {compile} from './buttons.mjs'
const game=Number(process.argv[2]),t=({14:141,19:56,48:120})[game]
const o=JSON.parse(gunzipSync(readFileSync(`blind/${game}.jsonl.gz`)).toString().split('\n')[t]).observation
const z=enumerate(o,true)
const entries=[]
function walk(n,stem=[],show=0){
  if(n.seen&&!show)show=n.j
  if(n.ends){
    for(const [i,path]of n.ends)entries.push([stem,show,i,path.length])
  }else for(const [k,c]of n.moves)walk(c,[...stem,k],show)
}
walk(z.root)
const {frontier}=backup(z,true)
const plans=frontier.map(p=>({e:p.e,l:p.l,...compile(o,z,p)}))
console.log(JSON.stringify({entries,plans}))

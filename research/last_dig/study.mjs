import {readFileSync,writeFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {compile} from './cut.mjs'
import {signals} from './signals.mjs'
const [dir,dest]=process.argv.slice(2)
const read=f=>gunzipSync(readFileSync(dir+'/'+f+'.gz')).toString().trim().split('\n').map(JSON.parse)
const rows=[]
for(const {i,t,o,menu}of read('queries')){
  if(!Object.keys(menu).some(k=>menu[k].upper))continue
  const {v,arms,scores}=signals(o,compile(o))
  if(!scores[3])continue
  rows.push({i,t,g:o.g,unit:v.unit,arms,scores})
}
writeFileSync(dest,JSON.stringify(rows)+'\n')

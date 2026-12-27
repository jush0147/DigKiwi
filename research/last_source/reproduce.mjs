// Run from the DigKiwi repository root using Node 22.12+ or 24.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {audit} from './audit.mjs'

const old='research/shape_credit/'
const gz=path=>gunzipSync(readFileSync('research/'+path)).toString('utf8')
const get=(path,t)=>JSON.parse(gz(path).trim().split('\n')[t])
const input={panel:JSON.parse(gz('shape_credit/blind/chosen.gz')),
             dev:JSON.parse(gz('shape_credit/dev/chosen.gz'))}
const row34=get('fast_release/blind/34.jsonl.gz',77)
const row7=get('shape_credit/blind/07.jsonl.gz',82)
const paired=readFileSync(old+'blind/paired.csv','utf8')
const files=audit(input,row34,row7,paired)
for(const [file,str] of Object.entries(files)){
  const saved=readFileSync('research/last_source/evidence/'+file,'utf8')
  if(saved.replaceAll('\r\n','\n')!==str) throw Error('mismatch in '+file)
}
console.log(files['summary.json'])
console.log('All six archived outputs reproduced.')

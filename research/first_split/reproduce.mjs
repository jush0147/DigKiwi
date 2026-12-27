// From the project root with Node 22.12+ or Node 24.
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {work} from './work.mjs'
import {collect,testRow,example,results} from './check.mjs'

const read=p=>readFileSync('research/'+p,'utf8').replaceAll('\r\n','\n')
const inflate=p=>gunzipSync(readFileSync('research/shape_credit/'+p)).toString('utf8')
const panels={}
for(const g of ['blind','dev'])
  panels[g]=['chosen','tested'].map(f=>JSON.parse(inflate(g+'/'+f+'.gz')))
const {old,partial}=collect(panels)
const obs=JSON.parse(inflate('blind/41.jsonl.gz').trim().split('\n')[107])
const z=panels.blind[1][41].find(x=>x.t===107)
const details=example(z,obs)
const files=results(old.map(testRow),partial.map(testRow),
                    read('last_source/evidence/results.csv'),details)
for(const [g,records]of [['reference',old],['partial',partial]]){
  const rows=files[g+'.csv'].trim().split('\n').slice(1).map(s=>s.split(','))
  files[g+'_work.csv']=work(records,rows)
}
for(const [f,raw] of Object.entries(files)){
  if(read('first_split/evidence/'+f)!==raw)throw Error('Difference in '+f)
}
console.log(files['summary.json'])
console.log('All eight outputs match.')

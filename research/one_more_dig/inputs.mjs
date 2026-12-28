import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {collect} from '../first_split/check.mjs'
import assert from 'node:assert/strict'

export const read=p=>readFileSync('research/'+p,'utf8').replaceAll('\r\n','\n')
const inflate=p=>gunzipSync(readFileSync('research/'+p)).toString('utf8')
const panels={}
for(const g of ['blind','dev'])
  panels[g]=['chosen','tested'].map(f=>JSON.parse(inflate('shape_credit/'+g+'/'+f+'.gz')))
const {old,partial}=collect(panels)
const z41=panels.blind[1][41].find(x=>x.t===107)
export function observation(group,i,t) {
  const dir=group==='blind'?'shape_credit':'fast_release'
  return JSON.parse(inflate(dir+'/blind/'+String(i).padStart(2,'0')+'.jsonl.gz').trim().split('\n')[t])
}
export function records(group) {
  if(group==='split')return [z41.opts[0],z41.opts[4],z41.wide].map((w,j)=>{
    const x=JSON.parse(read('first_split/evidence/case41.json')).options[['A','B','Wide'][j]]
    return {id:['blind',41,107,j],z:z41,w,M:x.mask,K:x.until,
            paths:Object.fromEntries(Object.entries(x.paths).map(([k,v])=>[k,v.route]))}
  })
  const base='first_split/evidence/'+group
  const csv=read(base+'.csv').trim().split('\n').slice(1).map(s=>s.split(','))
  const paths=JSON.parse(read(base+'.json'))
  const items=group==='reference'?old:partial
  assert.equal(items.length,csv.length)
  return items.map(([g,i,t,j,z,w],index)=>{
    const id=[g,i,t,j],r=csv[index]
    assert.deepEqual(r.slice(0,6),[...id,w.m.replaceAll(',','/'),z.mask].map(String))
    assert.equal(r[16],'1')
    return {id,z,w,M:+r[12],K:+r[13],paths:paths[index]}
  })
}

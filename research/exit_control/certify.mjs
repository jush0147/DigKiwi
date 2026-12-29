// Construct keys for every affirmative word, including the Minus controls.
import {enumerate,matrix,witness} from './paths.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
const src=process.argv[2]
const seeds=JSON.parse(readFileSync(src+'/draw.json')).seeds
const read=name=>gunzipSync(readFileSync(src+'/'+name)).toString().trim()
const out={}
for(const i of seeds.keys()){
  const name=String(i).padStart(2,'0')
  const [f]=JSON.parse(read(name+'.json.gz'))
  if(!f)continue
  const {D,W}=f.pair,L=D+1
  const o=JSON.parse(read(name+'.jsonl.gz').split('\n')[f.t]).observation
  const z=matrix(o)
  const answers=out[i]={pos:{},neg:{}}
  for(const arm of ['pos','neg']){
    const e=f.pair[arm]
    for(const [idx,word]of W.entries()){
      if(e.labels[idx]!=='Y')continue
      const u={...e,H:z.H.slice(D),rem:z.rem-D,q:[...z.q.slice(L),...word]}
      const route=arm==='pos'?f.routes[word]:enumerate(u,2,3,{extension:true}).found[0].route
      const keys=witness(o,[...e.route,...route],word)
      if(arm==='pos')assert.deepEqual(keys.slice(L),f.book[word])
      answers[arm][word]={route,keys:keys.slice(L)}
    }
  }
}
console.log(JSON.stringify(out))

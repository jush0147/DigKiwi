import {compile} from './compile.mjs'
import {reduce} from './loss.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
for(const batch of ['dev','blind']){
  const data=readFileSync(new URL('../after_success/'+batch+'/cases.jsonl',import.meta.url)).toString().trim().split('\n').map(JSON.parse)
  const start=performance.now()
  let n=0,ms=0,c=0
  for(const {i,t,o,result}of data){
    const rep=compile(o,new Set(Object.keys(result)))
    const a=performance.now()
    const {output}=reduce(rep)
    ms+=performance.now()-a
    for(const [k,v]of Object.entries(result)){
      const {first,keep,free,upper}=v
      assert.deepEqual(output[k],{first,keep,free,firstUpper:first,upper},JSON.stringify({i,t,k,ref:v,val:output[k]}))
      n++
      c+=keep<upper
    }
    if((batch==='blind'&&i===11&&t===97)||(batch==='dev'&&i===85&&t===45))console.log({i,output},reduce(rep,'late').output)
  }
  console.log(batch,data.length,n,c,ms,performance.now()-start)
}

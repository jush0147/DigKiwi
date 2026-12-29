import {mkdtempSync,openSync,closeSync,unlinkSync,rmdirSync,writeFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'

export function query(host,obs){
  if(!obs.length)return []
  const dir=mkdtempSync('/tmp/return-path-'),file=dir+'/obs'
  writeFileSync(file,obs.map(o=>JSON.stringify(o)).join('\n')+'\n')
  const fd=openSync(file,'r')
  try{
    const r=execFileSync(host,{stdio:[fd,'pipe','inherit'],encoding:'utf8',maxBuffer:1<<25})
                 .trim().split('\n').map(JSON.parse)
    assert.equal(r.length,obs.length)
    return r
  }finally{closeSync(fd);unlinkSync(file);rmdirSync(dir)}
}

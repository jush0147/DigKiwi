import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
export function* samples(i,dir='blind'){
  const file=dir+'/'+String(i).padStart(2,'0')+'.jsonl.gz'
  const tr=gunzipSync(readFileSync(file)).toString().trim().split('\n').map(JSON.parse)
  tr.pop()
  for(const {observation:o,decision:d}of tr){
    if(o.hold&&d.action==='play'&&o.garbage_rows>=3&&o.garbage_rows<=5&&o.remaining>=10&&o.locked+o.garbage_rows+3<=240)yield o
  }
}

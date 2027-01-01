import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {run} from './evaluate.mjs'
const games=gunzipSync(readFileSync('../prefix_gates/blind/wide.jsonl.gz')).toString().trim().split('\n').map(JSON.parse)
for(let i=0;i<+process.argv[2];i++){
  const tr=games[i],end=tr.pop()
  console.log(JSON.stringify(run(tr,end)))
}

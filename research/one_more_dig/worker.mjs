import {records} from './inputs.mjs'
import {audit} from './audit.mjs'
const [panel,offset='0',stride='1']=process.argv.slice(2)
for(const [i,r] of records(panel).entries())if(i%(+stride)===+offset)
  console.log(JSON.stringify([i,audit(r)]))

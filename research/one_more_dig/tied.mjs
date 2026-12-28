import {emit} from './batch.mjs'
import {records} from './inputs.mjs'
import {sweep} from './sweep.mjs'
export function tied() {
  const a=records('reference')
  const same=(x,y)=>x.id.slice(0,3).join()===y.id.slice(0,3).join()&&x.M===y.M&&x.K===y.K
  return a.flatMap((x,i)=>x.M&&a.some(y=>x!==y&&same(x,y))?[i]:[])
}
const [offset='0',stride='1']=process.argv.slice(2)
for(const [j,i] of tied().entries())if(j%(+stride)===+offset)
  emit(sweep('reference',i))

import {emit} from './batch.mjs'
import {starters,test,variants} from './opening.mjs'
const [offset='0',stride='1']=process.argv.slice(2)
for(const [index,a] of starters().entries())if(index%(+stride)===+offset){
  const values={}
  for(const c of variants)values[c]=test(a,c)
  emit([index,{a,values}])
}

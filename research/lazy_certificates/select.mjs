// Among the nominal ties evaluate the actual value of flexibility,
// and also allow a nominal sacrifice for minimax regret.
import {build,gap} from './policies.mjs'

export function select(o,costs,limit=3000){
  const arms=build(o)
  const order=Object.keys(costs).sort((a,b)=>costs[b]-costs[a])
  const opt=costs[order[0]]
  const results={}
  let move=null,upper=Infinity,unknown=false
  for(const k of order){
    // A constant price of 2 is a valid adversarial assignment.
    if(2*(opt-costs[k])>upper)break
    let loss=0
    for(const h of order)if(h!==k){
      try{
        const z=gap(arms[k],arms[h],2,limit)
        loss=Math.max(loss,z.score)
      }catch(e){
        if(e.message!=='component budget')throw e
        unknown=true
        loss=null
        break
      }
    }
    results[k]=loss
    if(loss!==null&&loss<upper){upper=loss;move=k}
  }
  return {results,move:unknown?null:move,regret:unknown?null:upper}
}

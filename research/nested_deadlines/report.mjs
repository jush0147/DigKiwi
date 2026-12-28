import {information} from './information.mjs'
import assert from 'node:assert/strict'
import {size,sum} from './front.mjs'
import {count} from '../one_more_dig/matrix.mjs'

const json=a=>JSON.stringify(a,null,2)+'\n'
const lines=a=>a.map(v=>JSON.stringify(v)+'\n').join('')
const csv=a=>a.map(row=>row.join(',')+'\n').join('')
const fields=['queries','states','calls','bfs']
function summarize(rows){
  const totals=key=>Object.fromEntries(fields.map(k=>[k,sum(rows.map(v=>v[key][k]))]))
  const gaps=rows.filter(v=>!v.same).map(v=>v.i)
  const conflicts=rows.filter(v=>v.curve.length>1).map(v=>v.i)
  return {rows:rows.length,positive5:rows.filter(v=>v.short>0).length,
    positive6:rows.filter(v=>v.curve.at(-1)[1]>0).length,
    revealedAfter:rows.filter(v=>v.revealed).length,conflicts,gaps,
    baseline:totals('stats'),fast:totals('quick')}
}
function bound(rows){
  return csv([['index','group','game','locked','choice','holes','sixth_after_opening','total','max5','six_at_max5','max6','five_at_max6','gravity_agrees','frontier'],
    ...rows.map(r=>{
      const n=Object.keys(r.table).length
      const {total,w}=size((1<<n)-1)
      const [[s,t]]=r.curve,[a,b]=r.curve.at(-1)
      assert.equal(s,r.short*w)
      assert(s<=total&&t<=s&&b<=a)
      return [r.i,...r.id,r.holes,+r.revealed,total,s,t,b,a,+r.same,r.curve.map(v=>v.join('/')).join(' ')]
    })])
}
function caseTable(r){
  const rows=[['U','first','V_mask','n5_of_30','n6_of_30','n6_by_V_in_IOTSZJL','W_union_masks_by_V']]
  for(const [x,d]of Object.entries(r.table))for(const [key,[m,v,union]]of Object.entries(d))
    rows.push([x,key,m,5*count[m],sum(v),v.join('/'),union.join('/')])
  return csv(rows)
}

export function report(entries,variants,check){
  const files={},summary={},proofs=[]
  assert.equal(entries.length,439)
  const info=[['panel','index','total','max5','six_at_max5','legal6','early_V_at_a','early_W_at_b','full6']]
  for(const [panel,n] of [['reference',186],['partial',252],['wide21',1]]){
    const items=entries.filter(x=>x.record.panel===panel).sort((a,b)=>a.record.i-b.record.i)
    const rows=items.map((v,i)=>{
      assert.equal(v.record.i,i)
      if(v.witnesses)proofs.push(v.witnesses)
      return v.record
    })
    assert.equal(rows.length,n)
    files[panel+'.jsonl']=lines(rows)
    files[panel+'.csv']=bound(rows)
    summary[panel]=summarize(rows)
    info.push(...rows.map(information))
    if(panel==='wide21'){
      assert.deepEqual(rows[0].curve,[[210,150],[205,170],[200,181]])
      files['actions.csv']=caseTable(rows[0])
    }
  }
  assert.deepEqual(summary.reference.conflicts,[1,52])
  assert.deepEqual(summary.partial.conflicts,[30,40,53])
  assert.deepEqual(summary.partial.gaps,[235])
  assert.equal(proofs.length,6)
  files['information.csv']=csv(info)
  files['hand.json']=json(check)
  files['proofs.jsonl']=lines(proofs)
  summary.replays={policies:sum(proofs.map(r=>r.cases.length)),
    routes:sum(proofs.flatMap(r=>r.cases.map(p=>Object.keys(p.routes).length))),
    locks:sum(proofs.flatMap(r=>r.cases.map(p=>p.locks)))}
  variants.sort((a,b)=>a.fifth-b.fifth||a.col-b.col)
  assert.equal(new Set(variants.map(v=>v.fifth+'/'+v.col)).size,18)
  const data=[['hole5','O_left','short_of_30','six_at_max5_of_1080','max6_of_1080','h6_in_0123456789']]
  for(const v of variants){
    const cells=Object.values(v.scores)
    assert.equal(cells.length,9)
    assert(cells.every(c=>!c.upper&&c.curve[0][0]===4*v.short))
    const scores=[...'0123456789'].map(h=>h===v.fifth?'-':v.scores[h].curve.at(-1)[1])
    data.push([v.fifth,v.col,v.short,sum(cells.map(c=>c.curve[0][1])),sum(cells.map(c=>c.curve.at(-1)[1])),scores.join('/')])
  }
  const gain=c=>sum(data.slice(1).filter(a=>a[1]===c).map(a=>a[4]))
  const bit=sum(data.slice(1).filter(a=>a[1]===(a[0]>=8?6:8)).map(a=>a[4]))
  const upper=sum([...'013456789'].map(h=>Math.max(...data.slice(1).filter(a=>a[0]===h).map(a=>a[4]))))
  assert.equal(bit,upper)
  summary.board29={O6:gain(6),O8:gain(8),oneBit:bit,total:9720}
  files['board29.csv']=csv(data)
  files['board29.jsonl']=lines(variants)
  files['summary.json']=json(summary)
  return files
}

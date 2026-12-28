import assert from 'node:assert/strict'
import {drawings,relaxed} from '../last_source/geometry.mjs'

// Liberal, independent check of the crucial U=O slice. Supplied drawings
// have no connection to the primary solver's rotation indices.
function each(cap,h,source,hold,prep,emit){
  const floor=1023^(1<<h)
  for(const p of new Set([source,hold])) for(const shape of drawings[p]){
    for(let y=-1;y<=(prep?cap.length:-1);y++){
      if(y===-1&&shape[0]!==1<<h)continue
      let bad=false,grounded=y===-1
      const a=cap.slice()
      for(let i=0;i<shape.length;i++){
        const r=y+i
        if(r<0)continue
        if(shape[i]&cap[r]){bad=true;break}
        if(shape[i]&(r?cap[r-1]:floor))grounded=true
        a[r]|=shape[i]
      }
      if(!bad&&grounded)emit(a.filter(v=>v!==1023),p===source?hold:source,y===-1)
    }
  }
}

export function hand(item){
  const {z,w}=item
  const {states,winners}=relaxed(z,w,'O')
  const table={}
  const A='T/-1/128/448',B='T/-1/128/192/128'
  const blocked={noPrep:0,splitRow:0}
  for(const group of Object.values(drawings))for(const shape of group)for(const row of shape){
    assert.match(row.toString(2),/^1+0*$/)
  }
  for(const p of winners){
    const stats=table[p[0]]??={four:0,five:{},debt:{},six:{}}
    stats.four++
    let a=w.cap.slice(),hold=z.held
    const fixed=z.q+'O'
    for(const [t,step]of p.entries()){
      const [piece,b,...rows]=step.split('/')
      if(piece!==fixed[t]){assert.equal(piece,hold);hold=fixed[t]}
      for(let j=0;j<rows.length;j++)if(+b+j>=0)a[+b+j]|=+rows[j]
      a=a.filter(r=>r!==1023)
    }
    for(const v of 'ITSZJL'){
      function visit(cap,h,t,d,queue){
        each(cap,+z.h[d],queue[t],h,t-d<2,(next,saved,dig)=>{
          if(!dig)return visit(next,saved,t+1,d,queue)
          if(d===4){
            // Separate obstruction proof. Full enumeration continues below.
            if(p[0]===B){
              assert(next[0]>>3&1)
              if(t===6)blocked.noPrep++
              else{
                assert.equal(t,5)
                assert.deepEqual(next,[863,272])
                assert.equal(1023^next[0],(1<<5)|(1<<7))
                blocked.splitRow++
              }
            }
            stats.five[v]=(stats.five[v]||0)+1
            let need=0
            for(let i=0;(next[i]>>Number(z.h[5]))&1;i++)
              for(let x=0;x<10;x++)need+=1-((next[i]>>x)&1)
            const key=(t+1)+'/'+need
            stats.debt[key]=(stats.debt[key]||0)+1
            for(const last of 'ITSZJL')if(last!==v)
              visit(next,saved,t+1,5,queue+last)
          }else {
            const word=queue.slice(6)
            stats.six[word]=(stats.six[word]||0)+1
          }
        })
      }
      visit(a,hold,p.length,4,fixed+v)
    }
  }
  assert.deepEqual(blocked,{noPrep:575,splitRow:12})
  assert.equal(Object.keys(table[A].five).length,5)
  assert.equal(Object.keys(table[B].five).length,6)
  assert.equal(Object.keys(table[A].six).length,20)
  for(const [k,r]of Object.entries(table)){
    if(k!==B)assert(Object.keys(r.five).length<6)
    if(k!==A)assert.equal(Object.keys(r.six).length,0)
  }
  return {states,prefixes:winners.length,blocked,table}
}

// node menu.mjs EXIT_MAP_DIR < lucky_trial.tsv     For each board: seed, lock, unit, and for every first lock of #307's menu (type/turn/left/bottom) the board, hand and dig it leads to, its short wins and its extension wins.
import {readFileSync} from 'node:fs'
const dir=process.argv[2],{price,observation}=await import(dir+'/price.mjs'),{prepare}=await import(dir+'/../physical_sharing/reverse.mjs'),{types,forms}=await import(dir+'/../last_source/solver.mjs')
prepare()
const pop=x=>{let n=0;while(x){n+=x&1;x>>=1}return n}
function after(o,k){
  const [t,r,x,y]=k.split('/').map(Number),p=types[t],f=forms[p].find(f=>f.r===r&&f.x===x),rows=[...o.rows],g=o.garbage_rows
  f.rows.forEach((v,j)=>{if(rows[g+y+j]&v)throw Error('overlap');rows[g+y+j]|=v})
  const dig=rows.slice(0,g).some(v=>v===1023),rest=rows.slice(g).filter(v=>v!==1023)
  return [rest.reduce((s,v,i)=>s+BigInt(v)*(1n<<BigInt(10*i)),0n),types.indexOf(p===o.current?o.hold:o.current),Number(dig)].join(',')
}
for(const l of readFileSync(0,'utf8').trim().split('\n')){
  const [seed,lock,,obs]=l.split('\t'),o=JSON.parse(obs),q=observation(o)
  if(!q)continue
  const {menu,unit}=price(q)
  console.log([seed,lock,q.g,q.g>=5?q.last.length:1,unit,Object.entries(menu).map(([k,m])=>after(o,k)+','+pop(m[0])+','+m[1]).join(';')].join('\t'))
}

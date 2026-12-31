import {solve,normalize,panel} from './solve.mjs'
const lo=+(process.argv[2]??0), hi=+(process.argv[3]??64)
for(const {game,t,o,decision} of panel(lo,hi)){
  const v=solve(o)
  if(v){
    const move=normalize(o,decision)
    if(!v.moves[move])throw Error('Missing '+[game,t,move])
    console.log(JSON.stringify({game,t,g:o.garbage_rows,hold:o.hold,q:o.current+o.next.join(''),move,...v}))
  }
}

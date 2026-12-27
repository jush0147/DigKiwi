// Node entry. All computation above is synchronous ECMAScript.
const fs=require('node:fs'),path=require('node:path');
const {execFileSync}=require('node:child_process');
const minos=JSON.parse(fs.readFileSync(path.join(__dirname,'../../support/guideline.json'),'utf8')).minos;

// Geometry relative to the top garbage row y=0. B[0] has y=1.
const F=1023, PIECES='IJLOSTZ';
function check(b,msg='mismatch'){ if(!b) throw Error(String(msg)); }
function trim(b){ while(b.length && !b[b.length-1]) b.pop(); return b; }
function pop(v){let n=0; for(;v;v&=v-1)n++; return n}
function bits(v){
  const a=[];
  while(v){const b=v&-v; a.push(b); v-=b}
  return a;
}
function col(bit){return 31-Math.clz32(bit)}
function suffix(B){
  let m=0;
  const a=Array(B.length+5).fill(0);
  for(let y=B.length;y>0;y--) a[y]=m|=B[y-1];
  a[0]=m;
  return a;
}
const shapes={};
for(const p of PIECES){
  const {coords,kicks,width:w,spawn}=minos[p];
  let cells=coords;
  const pose=[],floats=[],foot=[],staticDig=Array.from({length:10},()=>[]),unique=new Set();
  for(let r=0;r<4;r++){
    // The JSON keys for quarter turns index the DESTINATION orientation.
    const tests=[kicks['>'+((r+1)&3)]||[[0,0]],kicks['<'+((r+3)&3)]||[[0,0]],
      p==='O'?[[0,0]]:[[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]];
    const low=Math.min(...cells.map(c=>c[0]));
    const bottom=cells.filter(c=>c[0]===low);
    if(bottom.length===1) foot.push(cells.map(([i,j])=>[i-low,j-bottom[0][1]]));
    for(let x=-w;x<10;x++){
      if(cells.some(([i,j])=>x+j<0||x+j>=10))continue;
      const rows=[0,0,0,0];
      for(const [i,j] of cells) rows[i-low]|=1<<(x+j);
      trim(rows);
      const id=4*(x+4)+r;
      const turn=tests.map((K,t)=>K.map(([dy,dx])=>[64*dy,(x+dx+4)*4+((r+[1,3,2][t])&3)]));
      pose[id]={low,rows,turn,x,r};
      const key=rows.join(',');
      if(unique.has(key))continue;
      unique.add(key);floats.push(rows);
      if(pop(rows[0])===1)staticDig[col(rows[0])].push(rows);
    }
    cells=cells.map(([i,j])=>[w-1-j,i]);
  }
  shapes[p]={pose,foot,spawn,floats,staticDig};
}

// Simultaneous fit and hard-drop certificates across all ten potential holes.
function direct(B,A,G,p){
  let upper=0,lower=0;
  for(const form of shapes[p].foot){
    let u=F,l=F;
    for(const [i,dx] of form){
      const a=i?F^(B[i-1]||0):F,b=F^A[i];
      u &= dx<0?a<<-dx:a>>dx;
      l &= dx<0?b<<-dx:b>>dx;
    }
    upper|=u;lower|=l;
  }
  return [upper,B.length+G<=17?lower:0];
}

function collision(B,h,y,rows){
  if(y<0||(!y&&h!==rows[0]))return true;
  for(let k=y?0:1;k<rows.length;k++)if(rows[k]&B[y+k-1])return true;
  return false;
}

function land(B,y,rows){
  let z=[],clears=0;
  for(let i=1;i<=Math.max(B.length,y+rows.length-1);i++){
    const v=B[i-1]|rows[i-y];
    if(v===F)clears++;
    else z.push(v);
  }
  return [z,clears];
}
function stamp(y,rows){return String.fromCharCode(y,...rows)}

// Return all anchored static placements and whether a straight fall suffices.
// h is the one-bit hole or zero for the sealed row.
function staticMoves(B,A,G,h,p,dig){
  let old=B.length,ans=[];
  for(const rows of dig?shapes[p].staticDig[col(h)]:shapes[p].floats){
    for(let y=dig?0:1;y<=(dig?0:old+1);y++){
      if(collision(B,h,y,rows))continue;
      if(y&&!collision(B,h,y-1,rows))continue;
      let straight=G+old<=17;
      for(let k=0;k<rows.length;k++) if(rows[k]&A[y+k]) straight=false;
      const [v,n]=land(B,y,rows);
      ans.push([v,dig?Math.max(G-1,3):n?G:9,straight,stamp(y,rows)]);
    }
  }
  return ans;
}

// Run a single graph traversal with the hole sealed (h=0), or a fixed open h.
// An opening can affect ordered kicks before the first sealed success, never after.
function traverse(B,G,p,h=0,paths=false){
  const {pose,spawn}=shapes[p];
  const queue=[],visited=new Set(),locked=new Set(),witness={};
  let hit=0,falls=0,turns=0,shadow=0;
  function add(y,id,path){
    const key=(y+8)*64+id;
    check(y>=-4&&y<=40);
    if(!visited.has(key)){visited.add(key);queue.push([y,id,path])}
  }
  function mark(bit,cmd,route){
    if(!(hit&bit)) {
      if(paths) witness[col(bit)]=cmd;
      if(route)turns|=bit;else falls|=bit;
    }
    hit|=bit;
  }
  const start=4*(spawn[1]+4);
  check(!collision(B,h,1+spawn[0]-G+pose[start].low,pose[start].rows));
  add(1+spawn[0]-G,start,'');
  for(let a=0;a<queue.length;a++){
    const [y,id,path]=queue[a],{low,rows,turn}=pose[id];
    let k=y+low;
    while(!collision(B,h,k-1,rows))k--;
    locked.add(stamp(k,rows));
    if(!h&&k===1&&pop(rows[0])===1&&!collision(B,rows[0],0,rows))mark(rows[0],path+'!',0);
    if(h&&k===0)mark(h,path+'!',0);
    if(k!==y+low)add(k-low,id,paths?path+'v':'');
    for(const dx of [-4,4]){
      const f=pose[id+dx];
      if(f&&!collision(B,h,y+f.low,f.rows))
        add(y,id+dx,paths?path+(dx<0?'l':'r'):'');
    }
    for(let t=0;t<3;t++){
      let accepted=false;
      for(const [move,q] of turn[t]){
        const f=pose[q];
        if(!f)continue;
        const y2=y+move/64,base=y2+f.low;
        if(!h&&base===0&&pop(f.rows[0])===1&&!collision(B,f.rows[0],0,f.rows)){
          if(!accepted)mark(f.rows[0],path+'><2'[t]+'!',1);
          else shadow|=f.rows[0];
        }
        if(!accepted&&!collision(B,h,base,f.rows)){
          add(y2,q,paths?path+'><2'[t]:'');
          if(!paths)break;
          accepted=true;
        }
      }
    }
  }
  return {hit,locked,poses:queue.length,witness,falls,turns,shadow};
}

// Build a graph from a single public root. The solver never reads a reference graph.
function solve(x,exact=false,tailBatch=false){
  const g=x.g,N=x.words.length,holes=Array.from(x.holes,c=>1<<Number(c));
  const valid=F^holes[g-1],full=(1n<<BigInt(N))-1n,expand=[0n];
  for(let i=1;i<=F;i++)expand[i]=expand[i&(i-1)] | (full<<BigInt(col(i&-i)*N));
  const all=expand[valid],stride=all/full;
  const options=[];
  for(let n=0;n<g+3;n++){
    const by={};
    for(let w=0;w<N;w++){
      const c=(x.tape+x.words[w])[n];
      by[c]=(by[c]||0n)|(1n<<BigInt(w));
    }
    const choices={};
    for(const hold of PIECES){
      const list=[];
      for(const c in by){
        const m=by[c]*stride;
        list.push([c,hold,m]);
        if(c!==hold)list.push([hold,c,m]);
      }
      choices[hold]=list;
    }
    options.push(choices);
  }
  const seen=new Map(),tailSeen=new Map(),memo=new Map(),rows=[];
  const stats={old:0,last:0,tries:0,unionFit:0,unionDrop:0,queried:0,
               sealed:0,open:0,poses:0,winning:0};
  function key(B,G,p,h){return p+String.fromCharCode(G,h,...B)}
  function get(B,G,p,h,short=false){
    const tag=key(B,G,p,h);
    let z=memo.get(tag);
    if(z===undefined||(!short&&!z.locked)){
      z=traverse(B,G,p,h);
      stats.poses+=z.poses;
      if(h)stats.open++; else stats.sealed++;
      memo.set(tag,short?{hit:z.hit}:z);
    }
    return z;
  }
  function end(B,G,n,H){
    if(n<g+2){
      const k=key(B,G,H,n);
      let v=tailSeen.get(k);
      if(!v){v=finish(B,G,n,H);tailSeen.set(k,v)}
      return v;
    }
    return finish(B,G,n,H);
  }
  function finish(B,G,n,H){
    stats.last++;
    const A=suffix(B);
    let lo=0n,hi=0n;
    const opts=options[n][H];
    for(const [p,hold,m] of opts){
      if((lo&m)===m)continue;
      let [u,l]=direct(B,A,G,p);
      u&=valid;l&=valid;
      stats.tries++;stats.unionFit+=pop(u);stats.unionDrop+=pop(l);
      if(exact && (expand[u&~l]&m&~lo)){
        stats.queried++;
        l=get(B,G,p,0,true).hit&valid;
        check((l&~u)===0);
      }
      lo|=expand[l]&m;
      hi|=expand[u]&m;
    }
    if(n<g+2){
      for(const [p,hold,m] of opts){
        if((lo&m)===m)continue;
        for(const [z,a,straight,id] of staticMoves(B,A,G,0,p,false)){
          if((lo&m)===m)break;
          const [bot,top]=end(z,a,n+1,hold);
          if(exact){
            if((bot&m&~lo) && (straight||get(B,G,p,0).locked.has(id)))lo|=bot&m;
          }else{
            if(straight)lo|=bot&m;
            hi|=top&m;
          }
        }
      }
    }
    return [lo,exact?lo:hi];
  }
  function visit(B,G,n,d,H){
    const h=holes[d];
    if(d<g&&(B[0]&h)&&pop(B[0])+4*(2-n+d)<10)return null;
    const tag=H+String.fromCharCode(n,d,G,...B);
    if(seen.has(tag))return seen.get(tag);
    let lo=0n,hi=0n,children=[];
    if(d===g){
      [lo,hi]=end(B,G,n,H);
    }else{
      stats.old++;
      const A=suffix(B);
      for(const [p,hold,m] of options[n][H]){
        for(let dig=1;dig>=Number(n-d===2);dig--){
          if(dig&&(B[0]&h))continue;
          for(const [z,a,straight,id] of staticMoves(B,A,G,h,p,dig)){
            const j=visit(z,a,n+1,d+dig,hold);
            if(!j||!(j.hi&m))continue;
            if(exact&&!straight&&!get(B,G,p,h).locked.has(id))continue;
            const ok=exact||straight;
            if(ok)lo|=m&j.lo;
            hi|=m&j.hi;
            // Keep successful edges of the relaxation for selective verification.
            if(!exact||d<g-2)children.push([j,m,ok,p,id]);
          }
        }
      }
    }
    if(!hi){seen.set(tag,null);return null}
    check(!(lo&~hi));
    const node={n,d,G,lo,hi,children,B,H};
    stats.winning++;
    if(d<g-2)rows.push(node);
    seen.set(tag,node);
    return node;
  }
  if(tailBatch)return {end,stats};
  const root=visit(trim(x.b.slice()),g,0,0,x.hold);
  const graph={stats,root,rows,g,all,N,expand,valid,stride};
  graph.refine=()=>{
    check(!exact);
    exact=true;
    tailSeen.clear();
    seen.clear();
    const visits=[0,0,0,0,0];
    function sharpen(s){
      if(s.sharp)return s.hi;
      s.sharp=true;
      visits[0]++;
      const {B,G,H,n,d,lo,hi}=s;
      const fullInfo=d>=g-2;
      if(fullInfo&&lo===hi){visits[1]++;return hi}
      let v=fullInfo?lo:0n;
      if(d===g){
        visits[2]++;
        v=end(B,G,n,H)[0];
      }else{
        const next=[];
        for(const a of s.children){
          const [j,m,straight,p,id]=a;
          if(fullInfo&&!(j.hi&m&~v)){visits[3]++;continue}
          if(!straight&&!get(B,G,p,holes[d]).locked.has(id)){visits[4]++;continue}
          const hit=sharpen(j)&m;
          v|=hit;
          if(!fullInfo&&hit)next.push(a);
        }
        s.children=next;
      }
      check(!(lo&~v)&&!(v&~hi));
      return s.hi=v;
    }
    if(root)sharpen(root);
    graph.rows=rows.filter(s=>s.sharp);
    return visits;
  };
  return graph;
}

// Counts on disjoint public information blocks. At d>=g-2 the world is known.
function count(x){
  let s=0;
  while(x){s+=pop(Number(x&0xffffffffn));x>>=32n}
  return s;
}
function *tables(mask,k){
  if(k===1){yield [mask];return}
  const first=mask&-mask,rest=mask^first;
  for(let v=rest;;v=(v-1)&rest){
    if(pop(rest^v)>=k-1)
      for(const c of tables(rest^v,k-1))yield [first|v,...c];
    if(!v)break;
  }
}
function evaluate(x,graph,side){
  const {root,valid,N,all,expand,g,rows}=graph;
  const groups=[];
  for(let n=0;n<=g;n++){
    const by=new Map();
    for(let i=0;i<N;i++){
      const q=x.words[i].slice(0,n);
      by.set(q,(by.get(q)||0n)|(1n<<BigInt(i)));
    }
    groups[n]=[...by.values()].map(m=>m*graph.stride);
  }
  const letters=bits(valid);
  const unknown=[valid];
  if(!root||!root[side])return {strict:0,floor:0,min:1,code:unknown};
  function roll(show){
    for(const s of rows){
      s.early=s.G+s.d>g;
      const cells=show&&s.early?letters:unknown;
      const moves=s.children.filter(([j,m,ok])=>j[side]&&(ok||side==='hi')).map(([j,m])=>{
        check(m===all);
        return j;
      });
      let goal=0n;
      s.moves=moves;
      if(moves.length)for(const cell of cells){
        for(const word of groups[s.n]){
          const mask=word&expand[cell];
          if(!(s[side]&mask))continue;
          let best=0,current=0n;
          for(const j of moves){
            const take=mask&(j.d>=g-2?j[side]:j.goal);
            const score=count(take);
            if(score>best){best=score;current=take}
          }
          goal|=current;
        }
      }
      s.goal=goal;
    }
    return count(root.goal);
  }
  const floor=roll(false),strict=roll(true);
  if(floor===strict)return {strict,floor,min:1,code:unknown};
  // Only descend through ties. Cache post-refill answers per code cell.
  for(const s of rows){s.part=new Map();s.memo=new Map()}
  function ties(s,b){
    if(s.part.has(b))return s.part.get(b);
    const target=count(b&s.goal);
    const v=s.moves.filter(j=>count(b&(j.d>=g-2?j[side]:j.goal))===target);
    s.part.set(b,v);
    return v;
  }
  function someFits(s,word,cell){
    if(s.d>=g-2)return true;
    const key=word&expand[cell];
    if(!(key&s.goal))return true;
    if(s.memo.has(key))return s.memo.get(key);
    let options=null;
    for(const x of bits(cell)){
      const b=word&expand[x];
      if(!(b&s.goal))continue;
      const best=ties(s,b);
      options=options===null?best:options.filter(j=>best.includes(j));
    }
    const ok=options.some(j=>groups[j.n].every(w=>!(w&word)||someFits(j,w,cell)));
    s.memo.set(key,ok);
    return ok;
  }
  function fits(s,word,code){
    if(s.d>=g-2||!(word&s.goal))return true;
    if(s.early)return code.every(cell=>someFits(s,word,cell));
    return ties(s,word).some(j=>groups[j.n].every(w=>!(w&word)||fits(j,w,code)));
  }
  for(let k=2;k<=9;k++)for(const code of tables(valid,k))
    if(fits(root,all,code))return {strict,floor,min:k,code};
  throw Error('singleton code failed');
}
function bounds(x){
  const graph=solve(x,false),lo=evaluate(x,graph,'lo'),hi=evaluate(x,graph,'hi');
  check(lo.strict<=hi.strict&&lo.floor<=hi.floor);
  const value=lo.strict===hi.strict, cert=value&&lo.min===hi.min;
  if(value)check(lo.min>=hi.min);
  return {stats:graph.stats,lo,hi,value,cert};
}
function exactRoot(x){
  const graph=solve(x,true);
  return {stats:graph.stats,...evaluate(x,graph,'hi')};
}

function selective(x){
  const graph=solve(x),lo=evaluate(x,graph,'lo'),hi=evaluate(x,graph,'hi');
  const initial={...graph.stats};
  const solved=lo.strict===hi.strict&&lo.min===hi.min;
  let visits=[0,0,0,0,0],chosen=lo;
  if(!solved){
    visits=graph.refine();
    chosen=evaluate(x,graph,'hi');
  }
  return {initial,lo,hi,solved,visits,chosen,stats:graph.stats};
}

// Independent moving-piece representation, with an actual open column.
// Construct each cell separately. No shifted row footprints or sealed tests.
function native(B,G,p,h,commands=null){
  const spec=minos[p],rows=[1023^(1<<h),...B],dirs=[spec.coords];
  for(let r=1;r<4;r++)dirs.push(dirs[r-1].map(([a,b])=>[spec.width-1-b,a]));
  function ok(y,x,r){
    const d=dirs[r];
    for(let j=0;j<4;j++){
      const Y=y+d[j][0],X=x+d[j][1];
      if(X<0||X>=10||Y<0||(rows[Y]>>X&1))return false;
    }
    return true;
  }
  function next(y,x,r,key){
    if(key==='l'||key==='r'){
      const v=x+(key==='l'?-1:1);
      if(ok(y,v,r))return [y,v,r];
    }else if(key==='v'||key==='!'){
      while(ok(y-1,x,r))y--;
      return [y,x,r];
    }else{
      const d=(r+(key==='2'?2:key==='>'?1:3))%4;
      const offsets=p==='O'?[[0,0]]:key==='2'?
        [[0,0],[[1,0],[0,1],[-1,0],[0,-1]][r]]:spec.kicks[key+d];
      for(let j=0;j<offsets.length;j++){
        const yy=y+offsets[j][0],xx=x+offsets[j][1];
        if(ok(yy,xx,d))return [yy,xx,d];
      }
    }
    return null;
  }
  const start=[spec.spawn[0]-G+1,spec.spawn[1],0];
  function hit(y,x,r){return dirs[r].some(([i,j])=>y+i===0)}
  check(ok(...start));
  if(commands!==null){
    let q=start;
    for(const k of commands){q=next(...q,k);check(q,commands)}
    return hit(...q);
  }
  const queue=[start],seen=new Set();
  let can=false;
  const prep=new Set();
  for(let a=0;a<queue.length;a++){
    const [y,x,r]=queue[a],id=256*(y+8)+4*x+r;
    if(seen.has(id))continue;
    seen.add(id);
    check(y<=40);
    const [k]=next(y,x,r,'!');
    if(hit(k,x,r))can=true;
    else{
      const z=B.slice();
      for(const [i,j] of dirs[r])z[k+i-1]|=1<<(x+j);
      const v=Array.from(z,w=>w||0).filter(t=>t!==1023);
      prep.add(v.join(','));
    }
    for(const key of 'v2<>rl'){
      const q=next(y,x,r,key);
      if(q)queue.push(q);
    }
  }
  return {can,poses:seen.size,prep};
}

function synthetic(){
  const rows=[];
  for(let m=0;m<1023;m++)rows.push([trim([m]),9]);
  // Every pair of single nonzero cells in two rows, every G.
  for(let g=3;g<=9;g++)for(let a=0;a<10;a++)for(let b=0;b<10;b++)
    rows.push([[1<<a,1<<b],g]);
  // Four reproducible occupancy densities, up to the height 19 boundary.
  let state=8007;
  function draw(){state=(Math.imul(1664525,state)+1013904223)>>>0;return state>>>22}
  for(let k=0;k<256;k++){
    const B=[];
    for(let t=0;t<3+k%8;t++){
      let a=draw(),b=draw(),v=[a&b,a,a|b,a&b&draw()][k%4];
      B.push(v===1023?1022:v);
    }
    rows.push([trim(B),9]);
  }
  return rows;
}
function auditSample(begin,end){
  const boards=synthetic(),examples={};
  const stats={inputs:0,geometry:0,direct:0,reachable:0,closures:0,open:0,sealed:0,
    equal:0,failed:0,prepared:0,extraKick:0,badLate:0};
  for(let i=begin;i<Math.min(end,boards.length);i++){
    const [B,G]=boards[i];
    for(const p of PIECES){
      const [u,l]=direct(B,suffix(B),G,p);
      const t=traverse(B,G,p,0,true);
      const prep=new Set();
      for(const id of t.locked){
        const [y,...rows]=Array.from(id,c=>c.charCodeAt(0));
        prep.add(land(B,y,rows)[0].join(','));
      }
      check(!(l&~t.hit)&&!(t.hit&~u));
      stats.inputs++;
      stats.geometry+=pop(u);stats.direct+=pop(l);stats.reachable+=pop(t.hit);
      stats.sealed+=t.poses;
      stats.equal+=Number(l===u);
      const cases={shaftMiss:t.hit&~l,staticMiss:u&~t.hit,
                   lateKick:t.shadow&~t.hit,kick:t.turns&~l};
      for(const k in cases)if(cases[k]&&!examples[k]){
        const h=col(cases[k]&-cases[k]);
        examples[k]={i,B,G,p,h,lower:l,upper:u,exact:t.hit,path:t.witness[h]||''};
      }
      stats.extraKick+=pop(cases.kick);stats.badLate+=pop(cases.lateKick);
      for(let h=0;h<10;h++){
        const z=native(B,G,p,h);
        stats.closures++;
        stats.open+=z.poses;
        check(z.can===!!(t.hit&(1<<h)),[i,p,h]);
        if(z.can)check(native(B,G,p,h,t.witness[h]),[i,p,h]);
        else{
          stats.failed++;
          check(z.prep.size===prep.size&&[...z.prep].every(q=>prep.has(q)),[i,p,h]);
          stats.prepared+=prep.size;
        }
      }
    }
  }
  return {begin,end:Math.min(boards.length,end),stats,examples};
}

// Recompute all suffix answer masks at d=g, not just the chosen policy.
function tailAudit(x,prior){
  const solver=solve(x,true,true);
  const counts=[0,0,0];
  let worlds=0,ones=0,tags=0;
  for(const [[n,d,B,H,G],_,choices] of prior[2]){
    if(d!==x.g)continue;
    const [found]=solver.end(trim(B.slice()),G,n,H);
    let expected=0n;
    for(const [h,arms] of choices)
      for(const [w] of arms)expected|=BigInt(w)<<BigInt(h*x.words.length);
    check(found===expected,[x.id,n,B,H,G,found.toString(),expected.toString()]);
    counts[n-d]++;
    worlds+=count(expected);
    tags+=9*x.words.length;
    if(count(expected)===1)ones++;
  }
  return {counts,worlds,tags,ones,stats:solver.stats};
}

const statsFields=['old','last','tries','unionFit','unionDrop','queried','sealed','open','poses','winning'];
function pack(stats){ return statsFields.map(k=>stats[k]) }
function add(t,s){
  for(const k in s) t[k]=(t[k]||0)+s[k];
  return t;
}
function makeRow(i,a,b,tail){
  function values(r){return [r.strict,r.floor,r.min,r.code]}
  return [i,values(a.lo),values(a.hi),values(b),pack(a.stats),pack(b.stats),
          [tail.counts,tail.worlds,tail.tags,tail.ones,pack(tail.stats)]];
}

function referenceCheck(i,a,b,t,s){
  const strict=t?t[0][0]:0,floor=t?t[0][1][1]:0,k=s?s[0].length:1;
  check(a.lo.strict<=strict&&a.hi.strict>=strict&&a.lo.floor<=floor&&a.hi.floor>=floor,i);
  check(b.strict===strict&&b.floor===floor&&b.min===k,i);
  if(a.value)check(a.lo.min>=k&&k>=a.hi.min,i);
  if(a.cert)check(a.lo.min===k,i);
  if(s){
    const valid=code=>s[1].some(c=>String(c)===String(code));
    check(valid(b.code)&&(!a.cert||valid(a.lo.code)),i);
  }
}

function report(outcomes,synthetics,results){
  const selectiveCounts={}, visits=[0,0,0,0,0];
  const totals={},byG={},byK={},upper={},lower={},full={},hybrid={},tailStats={},tails=[0,0,0];
  const disagreements=[],falseAgree=[],selected=[];
  const rows=outcomes.map(({i,x,a,b,t,s,tail})=>{
    referenceCheck(i,a,b,t,s);
    const active=Number(b.strict>0),costly=Number(b.min>1);
    const delta={n:1,active,costly,cert:+a.cert,certActive:active*a.cert,certCostly:costly*a.cert,
      agree:+a.value,lowerExact:+(a.lo.strict===b.strict),upperExact:+(a.hi.strict===b.strict),
      sameK:+(a.hi.min===a.lo.min),sameFloor:+(a.lo.floor===a.hi.floor),
      sameKWrong:+(a.hi.min===a.lo.min&&a.lo.min!==b.min)};
    add(byG[x.g]??={},delta); add(byK[active?b.min:0]??={},delta); add(totals,delta);
    add(lower,a.stats);
    add(full,b.stats);
    add(hybrid,a.stats);
    if(!a.cert)add(hybrid,b.stats);
    add(tailStats,tail.stats);
    tail.counts.forEach((n,j)=>tails[j]+=n);
    add(upper,{cases:tail.tags,wins:tail.worlds,single:tail.ones});
    if(a.value&&!a.cert)disagreements.push(i);
    if(delta.sameKWrong)falseAgree.push(i);
    if([35,126,164,298,483,553,583,592].includes(i))selected.push([i,a.lo,a.hi,b.strict,b.floor,b.min,b.code]);
    const r=results[i];
    check(JSON.stringify(r.initial)===JSON.stringify(a.stats));
    check(JSON.stringify(r.lo)===JSON.stringify(a.lo)&&JSON.stringify(r.hi)===JSON.stringify(a.hi));
    check(r.solved===a.cert&&r.chosen.strict===b.strict&&r.chosen.min===b.min);
    if(!a.cert)check(r.chosen.floor===b.floor&&String(r.chosen.code)===String(b.code));
    add(selectiveCounts,r.stats);
    r.visits.forEach((v,j)=>visits[j]+=v);
    return [...makeRow(i,a,b,tail),pack(r.stats),r.visits];
  });
  const synthetic={};
  for(const r of synthetics)add(synthetic,r.stats);
  return {rows,summary:{totals,byG,byK,bounds:lower,alwaysExact:full,hybrid,disagreements,
    falseAgree,selected,selectiveCounts,visits,tails,tailStats,tailScores:upper,synthetic}};
}

function read(name){
  const source=path.join(__dirname,'../moving_seam/evidence',name+'.xz');
  return execFileSync('xz',['-dc',source],{encoding:'utf8',maxBuffer:64*1024*1024})
    .trim().split('\n').map(JSON.parse);
}
function evidence(name){return fs.readFileSync(path.join(__dirname,'evidence',name),'utf8')}
function run(){
  const mode=process.argv[2]||'help';
  if(mode==='summary'){process.stdout.write(evidence('summary.json'));return}
  if(mode==='demo'){
    for(const p of 'LZ'){
      const B=[1,2],G=3;
      const t=traverse(B,G,p,0,true);
      console.log(p,direct(B,suffix(B),G,p),t.hit,t.witness,native(B,G,p,1).can);
    }
    return;
  }
  if(mode!=='check'&&mode!=='filter'){
    console.log('node verify.cjs [summary|demo|filter|check]');
    return;
  }
  const inputs=read('input'), lines=evidence('roots.jsonl').trim().split('\n');
  check(inputs.length===606&&lines.length===606);
  // Stage one does not consult the previous answers.
  const partial=inputs.map((x,i)=>{
    const r=selective(x),chosen=r.chosen;
    if(i%100===0)console.error('solved',i);
    return {x,i,r,chosen};
  });
  if(mode==='filter'){
    for(const {r:a,chosen,i} of partial){
      const [idx,lo,hi,result,measured,,,final,visited]=JSON.parse(lines[i]);
      check(i===idx&&String(measured)===String(pack(a.initial)));
      check(String(final)===String(pack(a.stats))&&String(visited)===String(a.visits));
      const packV=r=>JSON.stringify([r.strict,r.floor,r.min,r.code]);
      check(packV(a.lo)===JSON.stringify(lo)&&packV(a.hi)===JSON.stringify(hi));
      check(chosen.strict===result[0]&&chosen.min===result[2]);
    }
    console.log('All 606 classifications match.');
    return;
  }
  const exact=inputs.map(exactRoot);
  const both=inputs.map(bounds);
  const graphs=read('input.graph'),targets=read('analysis'),labels=read('signals');
  const outcomes=partial.map(({i,x})=>({
    i,x,a:both[i],b:exact[i],tail:tailAudit(x,graphs[i]),t:targets[i],s:labels[i]
  }));
  const samples=[];
  for(let i=0;i<1979;i+=100)samples.push(auditSample(i,i+100));
  const z=report(outcomes,samples,partial.map(v=>v.r));
  check(z.rows.map(x=>JSON.stringify(x)).join('\n')+'\n'===evidence('roots.jsonl'));
  check(JSON.stringify(samples,null,2)+'\n'===evidence('sample.json'));
  check(JSON.stringify(z.summary,null,2)+'\n'===evidence('summary.json'));
  console.log('All counts, minimum classifications, selected codes, tails and synthetic checks match.');
}
run();

use block_stacker::{Config, Ruleset, Stacker};
use std::{collections::HashMap, env, io::{self,Write}, rc::Rc};
extern "C" {
    fn setup();
    fn plan(rows:*const u16, height:i32, held:i32, q:*const u8, holes:*const u8,
            g:i32, width:i32, out:*mut i32)->i32;
    fn dx_for(p:i32,r:i32,x:i32)->i32;
}
const PC:&str="IJLOSTZ-";
const LIMIT:usize=120;
fn index(c:char)->u8 {PC.find(c).unwrap() as u8}
#[derive(Hash,PartialEq,Eq,Clone)]
struct Public {
    rows:Vec<u16>,
    holes:Vec<u8>,
    q:[u8;6],
    hold:u8
}
impl Public {
    fn get(s:&Stacker)->Self {
        assert!(s.deadline().iter().all(|&c|c==' '));
        let g=s.garbage_rows();
        assert!((3..=9).contains(&g));
        let mut b=vec![0u16;20];
        for ((i,j),_) in s.matrix(){ b[i as usize]|=1<<j; }
        while b.last()==Some(&0){b.pop();}
        assert!(b.len()<=g+8);
        let rows=b.split_off(g);
        let holes=b.into_iter().rev().map(|m|{
            assert_eq!(m.count_ones(),9);
            (1023^m).trailing_zeros() as u8
        }).collect();
        let mut q=[index(s.current_piece_type().unwrap());6];
        assert_eq!(s.next().len(),5);
        for i in 1..6 {q[i]=index(s.next()[i-1]);}
        Self{rows,holes,q,hold:index(s.held().unwrap_or('-'))}
    }
    fn choose(&self, width:i32, g:usize)->([i32;27],i32) {
        assert!(g<=self.holes.len());
        let mut v=[-1;27];
        let cost=unsafe{plan(self.rows.as_ptr(), self.rows.len() as i32, self.hold.into(),
             self.q.as_ptr(),self.holes[..g].as_ptr(), g as i32,width,v.as_mut_ptr())};
        (v,cost)
    }
}
fn act(s:&mut Stacker, code:i32)->(usize,usize){
    assert!((0..80).contains(&code));
    if code>=40 {assert!(s.hold());}
    let r=(code%40)/10;
    let p=s.current_piece_type().unwrap();
    if r!=0 {assert!(s.rotate(if r==3{-1}else{r}));}
    let dx=unsafe{dx_for(index(p).into(),r,code%10)};
    for _ in 0..dx.abs() {assert!(s.move_horizontal(dx.signum() as i16));}
    let (_,_,x,rot)=s.current_piece_ghost().unwrap();
    assert_eq!(s.ruleset().coords(p,rot).map(|(_,c)| x as i32+c as i32).min(),Some(code%10));
    let result=s.hard_drop();
    assert!(!s.is_top_out() && result.1<=1);
    result
}
// Piece count, progress and per-seam policy determine ONLY which public answer to execute.
fn goal(arm:&str,d:usize,g:usize)->usize {
    if d>=18 {return g}
    let gap=9-d%9;
    let k=match arm.as_bytes()[d/9]{
        b'L'=>if gap==1 {2} else {0},
        b'F'=>9,
        x @ b'0'..=b'5'=>(x-b'0') as usize,
        _=>panic!()
    };
    g.min(gap+k)
}
fn main(){
    unsafe{setup();}
    let args:Vec<_>=env::args().collect();
    let width:i32=args[1].parse().unwrap();
    let audit=env::var_os("AUDIT").is_some();
    let rules=Rc::new(Ruleset::jstris_180());
    let mut out=io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lines(){
        let seed:u64=line.unwrap().parse().unwrap();
        let init=Stacker::new(rules.clone(),Config::jstris_100l(Some(seed)));
        // Evaluator-only coupling checks, never sent to plan().
        let mut holes=Public::get(&init).holes;
        holes.extend(init.peek_future_holes(91).iter().map(|&x|x as u8));
        assert!(holes.windows(2).all(|p|p[0]!=p[1]));
        let pieces=init.peek_future_pieces(LIMIT+7);
        writeln!(out,"S {seed} {} {}",pieces.iter().collect::<String>(),
            holes.iter().map(|&x|char::from(x+b'0')).collect::<String>()).unwrap();
        let mut cache=HashMap::new();
        for arm in args[2].split(','){
            let mut s=init.clone();
            let mut d=0;
            let mut turns=0;
            let mut log=vec![];
            while d<27 && turns<LIMIT {
                let obs=Public::get(&s);
                let g=obs.holes.len();
                assert_eq!(obs.holes,holes[d..d+g]);
                assert_eq!(s.garbage_spawned(),d+g);
                let a=turns+usize::from(obs.hold!=7);
                assert_eq!(obs.q, std::array::from_fn(|i|index(pieces[a+i])));
                let h=goal(arm,d,g);
                let id=cache.len();
                let (id,v)=*cache.entry((d,a,obs.clone())).or_insert_with(||{
                    let (v,nodes)=obs.choose(width,g);
                    if audit{
                        for cut in 1..g{
                            let mut masked=obs.clone();
                            masked.holes.truncate(cut);
                            let (u,cost)=masked.choose(width,cut);
                            assert!(cost>=v[cut+17]);
                            assert_eq!((v[cut-1],v[cut+8]),(u[cut-1],u[cut+8]));
                        }
                    }
                    let b=obs.rows.iter().rev().fold(0u128,|x,&m|(x<<10)|u128::from(m));
                    write!(out,"D {id} {d} {g} {} {} {b:x} {nodes} ",obs.hold,a).unwrap();
                    for x in &v[..g] {write!(out,"{:02}",x+1).unwrap();}
                    write!(out," ").unwrap();
                    for x in &v[9..9+g] {write!(out,"{x}").unwrap();}
                    for x in &v[18..18+g] {write!(out," {x}").unwrap();}
                    writeln!(out).unwrap();
                    (id,v)
                });
                let code=v[h-1];
                if code<0 {break;}
                log.push(id);
                let (_,dig)=act(&mut s,code);
                d+=dig;turns+=1;
            }
            write!(out,"A {arm} {turns} {d}").unwrap();
            for id in log {write!(out," {id}").unwrap();}
            writeln!(out).unwrap();
        }
        out.flush().unwrap();
    }
}

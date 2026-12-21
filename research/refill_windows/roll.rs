use block_stacker::{Config, Ruleset, Stacker};
use std::{io::{self,Write}, rc::Rc};
extern "C" {
    fn setup();
    fn tick()->i64;
    fn fresh();
    fn decide(rows:*const u16, z:i32, hold:i32, q:*const u8, holes:*const u8,
              g:i32, mode:i32, out:*mut i32);
    fn dx_for(p:i32,r:i32,x:i32)->i32;
}
const PC:&str="IJLOSTZ-";
const LIMIT:usize=320;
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
        assert!((1..=9).contains(&g));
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
    fn choose(&self, g:usize, mode:i32)->[i32;6] {
        assert!(g<=self.holes.len());
        let mut v=[-1;6];
        unsafe{decide(self.rows.as_ptr(),self.rows.len() as i32,self.hold.into(),
                 self.q.as_ptr(),self.holes.as_ptr(),g as i32,mode,v.as_mut_ptr());}
        v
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
const ARMS:&[u8]=b"FGCSOK";
fn main(){
    unsafe{setup();}
    let rules=Rc::new(Ruleset::jstris_180());
    let mut out=io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lines(){
        let l=line.unwrap();
        let (order,seed)=l.split_once(' ').unwrap();
        let seed:u64=seed.parse().unwrap();
        let order:usize=order.parse().unwrap();
        let init=Stacker::new(rules.clone(),Config::jstris_100l(Some(seed)));
        let mut holes=Public::get(&init).holes;
        holes.extend(init.peek_future_holes(91).iter().map(|&x|x as u8));
        assert!(holes.windows(2).all(|p|p[0]!=p[1]));
        let pieces=init.peek_future_pieces(LIMIT+7);
        writeln!(out,"S {seed} {} {}",pieces.iter().collect::<String>(),
            holes.iter().map(|&x|char::from(x+b'0')).collect::<String>()).unwrap();
        let mut reference=None;
        for k in 0..ARMS.len(){
            let arm=ARMS[(order+k)%ARMS.len()] as char;
            let mode=match arm{'G'=>1,'C'=>2,_=>0};
            let mut s=init.clone();
            unsafe{fresh();}
            let mut log=Vec::new();
            let mut d=0;
            let mut end=9;
            let mut prior=0;
            let mut memo=-1;
            let mut nanos=0; let mut ens=0;
            while d<100 && log.len()<LIMIT {
                let obs=Public::get(&s);
                let g=obs.holes.len();
                assert_eq!(obs.holes,holes[d..d+g]);
                assert_eq!(s.garbage_spawned(),d+g);
                let a=log.len()+usize::from(obs.hold!=7);
                assert_eq!(obs.q,std::array::from_fn(|i|index(pieces[a+i])));
                if d>=end {end=d+g;}
                let start=unsafe{tick()};
                let h=match arm {
                    'K'=>end-d,
                    'O' if prior>0=>prior,
                    _=>g,
                };
                let v=if arm=='S' && prior>0 && memo>=0 {
                    [memo,-1,0,0,0,0]
                } else {
                    obs.choose(h,mode)
                };
                let elapsed=unsafe{tick()}-start; nanos+=elapsed; if prior>0 {ens+=elapsed;}
                if v[0]<0 {break;}
                let (lines,dig)=act(&mut s,v[0]);
                let b=obs.rows.iter().rev().fold(0u128,|x,&m|(x<<10)|u128::from(m));
                log.push((g,obs.hold,b,v,lines,dig));
                d+=dig;
                // Only a genuine zero-clear return. Previously full boards and
                // truncated tail refills are not switches.
                prior=if lines==0 && g<9 && s.garbage_rows()==9 {g} else {0};
                memo=v[1];
            }
            if "FGC".contains(arm){
                let trace:Vec<_>=log.iter().map(|(g,h,b,v,l,x)|(*g,*h,*b,v[0],v[1],v[2],v[5],*l,*x)).collect();
                if let Some(r)=&reference {assert_eq!(r,&trace);}else{reference=Some(trace);}
            }
            writeln!(out,"A {arm} {} {d} {ens} {nanos}",log.len()).unwrap();
            for (g,hold,b,v,lines,dig) in log {
                writeln!(out,"{g} {hold} {b:x} {} {} {} {} {} {} {lines} {dig}",
                    v[0],v[1],v[2],v[3],v[4],v[5]).unwrap();
            }
        }
        out.flush().unwrap();
    }
}

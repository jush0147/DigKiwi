// Reuse the independent Rust isolated-state verifier and its explicit refill.
#![allow(dead_code)]
mod base {
    include!("../nine_seams/verify.rs");

    pub fn study() {
        let rules=Rc::new(Ruleset::jstris_180());
        let mut total=0;
        let mut locks=0;
        for line in fs::read_to_string("target/ladder.txt").unwrap().lines() {
            let v:Vec<_>=line.split_whitespace().collect();
            let (holes,pieces)=(v[0],v[1]);
            let n:usize=v[2].parse().unwrap();
            let h:usize=v[3].parse().unwrap();
            let mut b=[0;20];
            for (i,x) in holes.bytes().take(9).enumerate(){b[8-i]=1023^(1<<(x-b'0'));}
            let mut s=init(&rules,b,9,"-",pieces);
            let mut d=0;
            let mut spawned=9;
            assert_eq!(v.len(),4+n+h);
            let check=|s:&Stacker,d:usize|{
                let (g,held,b,q)=match n {
                    14=>(8,'T',0x8020399u128,"JZIOLS"),
                    15=>(7,'Z',0x120u128,"ILJOSO"),
                    _=>panic!()
                };
                assert_eq!((d,s.garbage_rows(),s.held()),(8,g,Some(held)));
                let a=board(s);
                for j in 0..g {
                    assert_eq!(a[g-1-j],1023^(1<<(holes.as_bytes()[d+j]-b'0')));
                }
                assert_eq!(a[g..].iter().rev().fold(0u128,|x,&m|(x<<10)|u128::from(m)),b);
                assert_eq!(s.current_piece_type(),q.chars().next());
                assert_eq!(s.next()[..5],q[1..].chars().collect::<Vec<_>>());
            };
            for (t,x) in v[4..].iter().enumerate(){
                let c:i32=x.parse().unwrap();
                if c>=40 {assert!(s.hold());}
                let r=c%40/10;
                if r!=0 {assert!(s.rotate(if r==3{-1}else{r}));}
                let (p,_,x,rot)=s.current_piece_ghost().unwrap();
                let left=rules.coords(p,rot).map(|(_,j)|x as i32+j as i32).min().unwrap();
                let dx=c%10-left;
                for _ in 0..dx.abs(){assert!(s.move_horizontal(dx.signum() as i16));}
                let dig=lock(&mut s,100-d,holes,&mut spawned);
                if t>=n {assert_eq!(dig,1);}
                d+=dig;
                locks+=1;
                if t+1==n {check(&s,d);}
            }
            assert_eq!(d,8+h);
            total+=1;
        }
        println!("Rust checked {total} scripts, {locks} locks");
    }
}
fn main(){base::study();}

use block_stacker::{Ruleset, Stacker};
use std::{env, fs, rc::Rc};

type Board = [u16; 20];
fn board(s: &Stacker) -> Board {
    let mut b = [0;20];
    for ((i,j),_) in s.matrix() { b[i as usize] |= 1<<j; }
    b
}

fn init(r: &Rc<Ruleset>, b: Board, g: usize, held: &str, q: &str) -> Stacker {
    let mut cells = Vec::new();
    for (i,m) in b.iter().enumerate() {
        for j in 0..10 {
            if m>>j&1 != 0 {
                cells.push(((i as u16,j), if i<g {'G'} else {'T'}));
            }
        }
    }
    let mut t = q.chars();
    let s=Stacker::from_jstris_state(r.clone(),&cells,&[],t.next().unwrap(),
        held.chars().next().filter(|&x| x!='-'),&t.collect::<Vec<_>>());
    assert_eq!(s.garbage_rows(),g);
    assert!(!s.is_top_out());
    s
}

fn keys(s: &mut Stacker, k: &str) -> bool {
    k.chars().enumerate().all(|(i,c)| match c {
        'H' => i==0 && s.hold(),
        'l' => s.move_horizontal(-1),
        'r' => s.move_horizontal(1),
        '>' => s.rotate(1),
        '<' => s.rotate(-1),
        '2' => s.rotate(2),
        'd' => s.sonic_drop(),
        _ => panic!("unknown key"),
    })
}
fn lock(s:&mut Stacker, r:usize, holes:&str, spawned:&mut usize) -> usize {
    let (lines,d)=s.hard_drop();
    let g=s.garbage_rows();
    let new=if lines==0 {r.min(9)-g} else if d>0 && g<3 && r-d>g {1} else {0};
    for _ in 0..new {
        let col=if holes.is_empty(){
            let last=(1023^board(s)[0]).trailing_zeros() as u16;
            (last+1)%10
        } else {(holes.as_bytes()[*spawned]-b'0') as u16};
        assert_ne!(col, (1023^board(s)[0]).trailing_zeros() as u16);
        s.push_garbage_line(col);
        *spawned+=1;
    }
    assert!(!s.is_top_out() && board(s)[18..]==[0,0]);
    assert!(s.deadline().iter().all(|&x|x==' '));
    d
}
fn rows(a:&[&str])->Board {
    std::array::from_fn(|i| a[i].parse().unwrap())
}
fn main() {
    let dir=env::args().nth(1).unwrap();
    let read=|f:&str|fs::read_to_string(format!("{dir}/{f}")).unwrap();
    let mode=env::args().nth(2).unwrap();
    let rules=Rc::new(Ruleset::jstris_180());
    if mode=="lift" {return lift(&dir,&rules);}
    let raw=read(&mode);
    let input:Vec<_>=raw.lines().map(|l|l.split_whitespace().collect::<Vec<_>>()).collect();
    let mut number=[0;3];
    for line in read(&format!("{mode}.paths")).lines(){
        let a:Vec<_>=line.split_whitespace().collect();
        let v=&input[a[0].parse::<usize>().unwrap()];
        let first:i32=a[1].parse().unwrap();
        assert_eq!(a[0],v[0]);
        let g=v[2].parse().unwrap();
        let s0=init(&rules,rows(&v[5..]),g,v[3],&format!("{}IJLOSTZ",v[4]));
        for (which,p) in [a[2],a[3],a[5]].iter().enumerate() {
            if *p=="-" {continue;}
            let mut s=s0.clone();
            let mut r:usize=v[1].parse().unwrap();
            let mut spawned=g;
            let mut ds=vec![];
            assert!(p.ends_with('!'));
            if first>=0 {assert!(p.starts_with(a[2]));}
            for (i,k) in p.split_terminator('!').enumerate() {
                assert!(keys(&mut s,k),"{line}");
                let d=lock(&mut s,r,"",&mut spawned);
                if d==1 {ds.push(i);}
                r-=d;
            }
            assert_eq!(ds.len(),which+1);
            assert_eq!(ds[0],(-first).max(0) as usize);
            assert_eq!(*ds.last().unwrap()+1,p.matches('!').count());
            number[which]+=1;
        }
    }
    eprintln!("Local certificates (one, two, three) {number:?}");

    if mode=="extended"{return;}
    let mut cases=0;
    for line in read("bridges").lines(){
        let a:Vec<_>=line.split_whitespace().collect();
        let mut b=[0;20];
        for (i,x) in a[0].bytes().take(9).enumerate(){b[8-i]=1023^(1<<(x-b'0'));}
        for (j,p) in a[2..6].iter().enumerate(){
            if *p=="-" {continue;}
            let mut s=init(&rules,b,9,"-",&format!("{}IJLOSTZ",a[1]));
            let mut spawned=9;
            let mut d=0;
            let mut ninth=0;
            for (i,k) in p.split_terminator('!').enumerate(){
                if j==3 && i==8 {
                    assert!(p.starts_with(">lllll!>lll!>!2rrr!<rrrrr!>l!H>rr!<ll!"));
                    assert_eq!(spawned,11);
                    assert_eq!(s.current_piece_type().unwrap(),a[1].chars().nth(9).unwrap());
                    assert_eq!(s.next()[..4],a[1][10..].chars().collect::<Vec<_>>());
                    assert_eq!(s.held(),Some('O'));
                }
                assert!(keys(&mut s,k));
                let old=d;
                d+=lock(&mut s,100-d,&format!("{}{}",a[0],if a[0].ends_with('0'){"1234567890"}else{"0123456789"}),&mut spawned);
                if old==8 && d==9 {ninth=i+1;}
            }
            assert_eq!(d,if j==0 {9} else {11},"{line} {j}");
            if j<=1 {assert_eq!(ninth,9);}
            if j>=2 && a[3]=="-" {assert_eq!(ninth,10);}
            cases+=1;
        }
    }
    eprintln!("Bridge certificates {cases}");
    // A fixed action trace is replayed from each true nine-row state,
    // with no further supply. Compare to the real 100L observations.
    let data=read("past");
    let mut past=data.lines();
    while let Some(head)=past.next(){
        let h:Vec<_>=head.split_whitespace().collect();
        let n:usize=h[1].parse().unwrap();
        let log:Vec<Vec<_>>=past.by_ref().take(n).map(|l|l.split_whitespace().collect()).collect();
        for (i,start) in log.iter().enumerate(){
            if start[1]!="9" {continue;}
            let rem:usize=start[0].parse().unwrap();
            let mut s=init(&rules,rows(&start[3..]),9,start[2],&h[2][i+usize::from(start[2]!="-")..]);
            let mut outcome="end";
            let mut length=0;
            for (j,a) in log.iter().enumerate().skip(i){
                let g:usize=a[1].parse().unwrap();
                let d=rem-a[0].parse::<usize>().unwrap();
                assert_eq!(9-d,s.garbage_rows());
                let mut expected=[0;20];
                let live=rows(&a[3..]);
                expected[..20-g+9-d].copy_from_slice(&live[g-(9-d)..]);
                if board(&s)!=expected {outcome="geometry";break;}
                assert_eq!(s.held(),a[2].chars().next().filter(|&x|x!='-'));
                if !keys(&mut s,a[23].strip_suffix('!').unwrap()) {outcome="key";break;}
                let (_,dig)=s.hard_drop();
                length+=1;
                if s.is_top_out(){outcome="top";break;}
                let next=if j+1==n {0} else {log[j+1][0].parse::<usize>().unwrap()};
                if rem-next!=d+dig {outcome="dig";break;}
                if d+dig==9 {
                    outcome="match";
                    if j+1<n{
                        let after=rows(&log[j+1][3..]);
                        let ng=log[j+1][1].parse::<usize>().unwrap();
                        let mut end=[0;20];
                        end[..20-ng].copy_from_slice(&after[ng..]);
                        if board(&s)!=end {outcome="exit";}
                    }
                    break;
                }
            }
            println!("{} {i} {rem} {length} {outcome}",h[0]);
        }
    }
}
// Replay each finite path with continuing supply from the very first spawn.
// Holes below the ninth are isolated until the copied path ends. We also
// export each possible pair (10,11) at its final decision, now fully visible.
fn lift(dir:&str,rules:&Rc<Ruleset>) {
    use std::io::{BufWriter,Write};
    let mut out=BufWriter::new(fs::File::create(format!("{dir}/extended")).unwrap());
    let mut meta=BufWriter::new(fs::File::create(format!("{dir}/branches")).unwrap());
    let raw=fs::read_to_string(format!("{dir}/finite")).unwrap();
    let mut it=raw.lines();
    let mut id=0;
    while let Some(head)=it.next() {
        let (name,n)=head.split_once(' ').unwrap();
        let n:usize=n.parse().unwrap();
        let log:Vec<Vec<_>>=it.by_ref().take(n).map(|l|l.split_whitespace().collect()).collect();
        let mut tape=String::new();
        for (i,v) in log.iter().enumerate() {
            let offset=i+usize::from(v[1]!="-");
            tape.truncate(offset);
            tape.push_str(v[2]);
        }
        let start=rows(&log[0][3..]);
        let last=(1023^start[0]).trailing_zeros() as usize;
        let mut full=init(rules,start,9,"-",&tape);
        let mut finite=full.clone();
        let mut spawned=9;
        for (i,v) in log.iter().enumerate(){
            let g:usize=v[0].parse().unwrap();
            assert_eq!(finite.garbage_rows(),g);
            assert_eq!(board(&finite),rows(&v[3..]));
            let before=board(&full);
            let h=full.garbage_rows();
            let extra=h-g;
            assert_eq!(before[extra..],board(&finite)[..20-extra]);
            for game in [&finite,&full] {
                assert_eq!(game.current_piece_type(),v[2].chars().next());
                assert_eq!(game.next()[..5],v[2][1..].chars().collect::<Vec<_>>());
                assert_eq!(game.held(),v[1].chars().next().filter(|&p|p!='-'));
            }
            let cmd=v[23].strip_suffix('!').unwrap();
            assert!(keys(&mut finite,cmd)&&keys(&mut full,cmd),"{name} {i}");
            let (p,_,x,rot)=full.current_piece_ghost().unwrap();
            let left=rules.coords(p,rot).map(|(_,c)|x+c as i16).min().unwrap();
            let r=rot.rem_euclid(if "ISZ".contains(p){2}else{4});
            let code=40*i32::from(cmd.starts_with('H'))+10*r+left as i32;
            let (_,df)=finite.hard_drop();
            let d=lock(&mut full,91+g,"",&mut spawned);
            assert_eq!(df,d);
            let delta=full.garbage_rows()-finite.garbage_rows();
            assert_eq!(board(&full)[delta..],board(&finite)[..20-delta]);
            if i+1!=n {continue;}
            assert_eq!((g,d),(1,1));
            assert!(h>=3 && before[h-1]==start[0]);
            for a in 0..10 {
                for b in 0..10 {
                    if last==a||a==b {continue;}
                    let mut m=before;
                    for j in 0..h-1 {
                        let col=if j==0 {a} else {(b+j-1)%10};
                        m[h-2-j]=1023^(1<<col);
                    }
                    write!(out,"{id} 92 {h} {} {}",v[1],v[2]).unwrap();
                    for v in m {write!(out," {v}").unwrap();}
                    writeln!(out).unwrap();
                    writeln!(meta,"{id} {name} {n} {code} {last} {a} {b}").unwrap();
                    id+=1;
                }
            }
        }
    }
    assert_eq!(id,320*81);
}

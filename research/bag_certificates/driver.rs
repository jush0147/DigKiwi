#![allow(dead_code, unused_imports)]
include!("target/aug.rs");
#[derive(PartialEq,Eq,Debug,Copy,Clone)]
enum Mode { Physics, Stock, Aligned, Joint }
#[derive(Default)]
struct Counts {
    expand:usize, reuse:usize, local:usize, cross:usize, other:usize,
    reveal:usize, different:usize, refill:usize, checked:usize, interrupted:usize,
    cold_nodes:usize, drop_mask:usize, first_hold:usize, hypotheses:usize
}
#[derive(Clone,Copy)]
struct Proof {
    target:u16, epoch:u16, revealed:u8, known:u8, postmask:u8, spare:u8, tag:u16
}
fn bits(chars:&[u8])->u8 {
    let mut m=0;
    for &p in chars {assert_eq!(m & (1<<p),0);m|=1<<p;}
    m
}
// Remaining bag immediately before token A+1. The known slice starts
// with the next draw. It excludes the surplus piece (carry).
fn align(a:usize,known:&[u8],post:u8)->u8 {
    let r=7-(a+1)%7;
    let mut m=bits(&known[..r.min(known.len())]);
    if known.len()<r {assert_eq!(m&post,0);m|=post;}
    assert_eq!(m.count_ones() as usize,r);
    m
}
// Independent supply calculation via a count of unavoidable O pieces.
fn allowance(b:usize, carry:u8, known:&[u8], post:u8)->usize {
    let mut forced=usize::from(carry==O);
    let k=b.min(known.len());
    forced+=known[..k].iter().filter(|&&p|p==O).count();
    let n=b-k;
    let m=post.count_ones() as usize;
    if n>=m {forced+=usize::from(post&(1<<O)!=0)+(n-m)/7;}
    b+1-forced
}
impl IncSrsQuery<'_> {
    fn prefix(&self,s:SrsState)->&[u8] {
        self.known.get(1+s.depth as usize..).unwrap_or_default()
    }
    fn token(&self,s:SrsState,mut key:GlobalFailKey)->GlobalFailKey {
        let a=key.abs_lock as usize;
        let q=self.prefix(s);
        let bag=align(a,q,s.mask);
        let future=allowance(self.budget-s.depth as usize,s.carry,q,s.mask);
        assert_eq!(future, (100-key.abs_hole) as usize + s.spare as usize);
        assert_eq!((a+1+q.len()+s.mask.count_ones() as usize)%7,0);
        if matches!(self.cache.mode,Mode::Aligned|Mode::Joint) {
            key.mask=bag;
            key.spare=0;
            key.abs_draw_next=0;
        }
        key
    }
    fn save(&mut self,s:SrsState,old:GlobalFailKey,token:GlobalFailKey) {
        let curr=Proof{target:self.cache.target,epoch:self.obs.locked,
            revealed:self.base_abs_hole+self.obs.garbage_rows as u8,
            known:self.prefix(s).len() as u8,postmask:s.mask,spare:s.spare,tag:old.abs_draw_next};
        if curr.known==0 {self.cache.c.hypotheses+=1;}
        let previous=self.cache.failed.insert(token,curr);
        if let Some(x)=previous { assert!(x.target<curr.target); }
    }
    fn probe(&mut self,s:SrsState,old:GlobalFailKey,token:GlobalFailKey)->bool {
        let Some(p)=self.cache.failed.get(&token).copied() else {return false};
        if p.target<self.cache.target {return false;}
        if p.epoch==self.obs.locked && p.target==self.cache.target {
            self.cache.c.local+=1; return true
        }
        let k=self.prefix(s).len() as u8;
        assert!(p.epoch<=self.obs.locked && p.known<=k && p.spare>=s.spare);
        let shown=self.base_abs_hole+self.obs.garbage_rows as u8;
        assert!(p.revealed<=shown);
        let c=&mut self.cache.c;
        if p.target>self.cache.target {c.other+=1;} else {c.cross+=1;}
        if p.known<k {c.reveal+=1;}
        if p.known==0 && k>0 {c.drop_mask+=1;}
        if p.tag!=old.abs_draw_next {c.first_hold+=1;}
        if p.revealed<shown {c.refill+=1;}
        if p.postmask!=s.mask || p.spare!=s.spare || p.tag!=old.abs_draw_next {c.different+=1;}
        if self.cache.mode==Mode::Stock {assert_eq!(p.known,k);}
        if self.cache.verify {
            // Recompute the current subquery without any prior cache or
            // node usage. Only stock within-call memoization is allowed.
            let mut clean=GameCache::new(self.cache.target);
            let mut q=IncSrsQuery {cache:&mut clean, nodes:0, node_limit:262144,
                bt:self.bt,obs:self.obs,known:self.known,budget:self.budget,
                horizon:self.horizon,base_abs_hole:self.base_abs_hole,base_abs_draw:self.base_abs_draw};
            let r=q.possible(s);
            self.cache.c.cold_nodes+=q.nodes;
            match r {Ok(None)=>self.cache.c.checked+=1, Err(())=>self.cache.c.interrupted+=1,
                _=>panic!("certificate conflict {:?} {} {}",r,self.obs.locked,s.depth)}
        }
        true
    }
}

fn drive(bt:&BitSrsTables,filename:&str,mode:Mode,targets:&[u16],cap:usize,check:bool) {
    let lines:Vec<TraceLine>=BufReader::new(File::open(filename).unwrap()).lines()
        .map(|v|serde_json::from_str(&v.unwrap()).unwrap()).collect();
    let last=lines.last().unwrap();
    assert_eq!(last.status.as_deref(),Some("finish"));
    let finish=last.pieces.unwrap();
    assert_eq!(lines.len(),finish as usize+1);
    let seed=last.seed.as_ref().unwrap();
    let mut cache=GameCache::new(targets[0]);
    cache.mode=mode;cache.verify=check;
    let mut stopped=[false;3];
    for (i,row) in lines[..lines.len()-1].iter().enumerate() {
        let obs=row.observation.as_ref().unwrap();
        assert_eq!(i,obs.locked as usize);
        for (j,&requested) in targets.iter().enumerate() {
            let target=if requested==0 {finish} else {requested};
            let b=Bound{target};
            let sup=b.supply_upper(obs).unwrap();
            if stopped[j] || sup>obs.remaining+2 {continue;}
            let (o,n)=if requested!=0 && b.should_stop(obs).unwrap() {
                cache.c=Counts::default();
                (Outcome::ProvedFalse,0)
            } else {
                assert!(sup>=obs.remaining);
                run_inc_srs(bt,obs,target,cap,&mut cache)
            };
            if o==Outcome::ProvedFalse {assert!(target<finish);stopped[j]=true;}
            let c=&cache.c;
            println!("{seed},{finish},{requested},{cap},{mode:?},{i},{},{},{o:?},{n},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
                obs.garbage_rows,obs.remaining,c.expand,c.reuse,c.local,c.cross,c.other,c.reveal,c.different,c.refill,
                c.checked,c.interrupted,c.cold_nodes,c.drop_mask,c.first_hold,c.hypotheses,cache.failed.len());
        }
    }
}
include!("edges.rs");
fn main() {
    let bt=BitSrsTables::new(&FastShapeTable::jstris_180());
    let args:Vec<String>=env::args().collect();
    if args[1]=="--edges" {edges(&bt);return;}
    println!("seed,finish,target,budget,mode,lock,g,rem,result,nodes,expand,reuse,local,cross,other,reveal,different,refill,checked,interrupted,cold_nodes,hyp_to_known,first_hold,hypotheses,size");
    for path in &args[1..] {
        for target in [161,159] {
            for mode in [Mode::Physics,Mode::Stock,Mode::Aligned] {
                drive(&bt,path,mode,&[target],8192,true);
            }
        }
        drive(&bt,path,Mode::Joint,&[161,159],8192,true);
        for mode in [Mode::Stock,Mode::Aligned] {drive(&bt,path,mode,&[0],16384,true);}
    }
}

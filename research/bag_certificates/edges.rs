// Exhaustively compare possible visible suffixes with the remainder of
// the bag just before the next draw. No six-symbol window spans three bags.
fn enumerate(initial:u8, mask:u8, q:&mut Vec<u8>, stats:&mut [usize;4]) {
    let a=13-initial.count_ones() as usize;
    assert_eq!(align(a,q,mask),initial);
    assert_eq!((q.len()+mask.count_ones() as usize+7-initial.count_ones() as usize)%7,0);
    stats[0]+=1;
    if q.len()==6 {return;}
    for p in 0..7 {
        if mask&(1<<p)==0 {continue;}
        let mut rem=mask^(1<<p);
        if rem==0 {rem=ALL;}
        let n=q.len();
        q.push(p);
        stats[1]+=1;
        for b in [n,n+1,n+2,n+3,n+4,n+5,n+6,n+7,n+8,n+14,n+15] {
            let x=allowance(b,O,&q[..n],mask);
            let y=allowance(b,O,q,rem);
            let penalty=usize::from(b>n && b-n<(mask.count_ones() as usize) && p==O);
            assert_eq!(x-y,penalty);
            assert!(allowance(b+1,O,q,rem)>=y);
            stats[2]+=1;stats[3]+=penalty;
        }
        enumerate(initial,rem,q,stats);
        q.pop();
    }
}
fn hold_case(bt:&BitSrsTables,filled:bool) {
    // The same I is placed vertically above hole 1, exposing hole 0.
    // I,S,J,... play I directly. S,I,J,... play I via Hold.
    let source=if filled {"SIJOZTLI"} else {"ISJOZTLI"};
    let tape:Vec<char>=source.chars().collect();
    let mut rows=[0;20];
    for i in 0..9 {rows[8-i]=ROW^(1<<((i+1)%2));}
    let root=Observation{locked:0,garbage_rows:9,remaining:100,rows,current:tape[0],
        next:tape[1..6].try_into().unwrap(),hold:None};
    let initial=SrsCap::from_obs_exact(&root).unwrap();
    let mut out=vec![];
    let (a,b,_,_,_)=expand_bitboard_into_arena(bt,&initial,1,index('I'),false,&mut out);
    let desired=initial.put_exact(&[2,2,2],0).unwrap();
    assert!(out[a as usize..b as usize].contains(&desired));
    rows[8..11].fill(2);
    let j=1+usize::from(filled);
    let obs=Observation{locked:1,garbage_rows:8,remaining:99,rows,current:tape[j],
        next:tape[j+1..j+6].try_into().unwrap(),hold:filled.then_some('S')};
    assert!(SrsCap::from_obs_exact(&obs).unwrap()==desired);
    assert_eq!(hole(&obs,0),0);
    let old:Vec<_>=source.chars().take(6).map(index).collect();
    assert_eq!(non_o_supply(115,&root,root.bag_mask().unwrap()),100);
    for mode in [Mode::Stock,Mode::Aligned] {
        let mut cache=GameCache::new(115);
        cache.mode=mode;cache.verify=true;
        let mut q=IncSrsQuery{bt,obs:&root,known:&old,base_abs_draw:0,base_abs_hole:0,budget:115,
            horizon:14,node_limit:8192,nodes:0,cache:&mut cache};
        let s=SrsState {cap:desired,carry:index('S'),depth:1,dug:1,spare:0,mask:root.bag_mask().unwrap()};
        assert_eq!(q.possible(s),Ok(None));
        assert_eq!(cache.failed.len(),1);
        let (result,nodes)=run_inc_srs(bt,&obs,115,8192,&mut cache);
        assert_eq!(result,Outcome::ProvedFalse);
        assert_eq!(cache.c.cross,usize::from(mode==Mode::Aligned));
        assert_eq!(cache.c.first_hold,usize::from(filled && mode==Mode::Aligned));
        println!("source {source} held {filled} {mode:?} new nodes {nodes} reuses {} first_hold {}",
                 cache.c.cross,cache.c.first_hold);
    }
}
// Same static final subproblem, singleton bag remainder, one lock left.
// Ordinary mass 7 = 4*159 - 99 (mod 10), no reachability assumption.
fn counterexample(bt:&BitSrsTables) {
    let mut rows=[0;20];
    rows[0]=ROW^1;rows[1]=1016;
    let obs=Observation{locked:152,garbage_rows:1,remaining:1,rows,current:'I',
        next:['O','J','S','Z','L'],hold:None};
    let cap=SrsCap::from_obs_exact(&obs).unwrap();
    for p in ['S','I'] {
        let s=SrsState {cap,carry:O,depth:7,dug:0,spare:0,mask:1<<index(p)};
        let mut cache=GameCache::new(160);
        cache.mode=Mode::Aligned;
        let mut q=IncSrsQuery{bt,obs:&obs,known:&[],base_abs_draw:152,base_abs_hole:99,budget:8,
            horizon:14,node_limit:8192,nodes:0,cache:&mut cache};
        let r=q.possible(s).unwrap();
        assert_eq!(r,if p=='S' {None} else {Some(Outcome::SurvDugAll)});
        println!("static A 159 D 99 carry O spare 0 final draw {p} result {r:?}");
    }
}
fn edges(bt:&BitSrsTables){
    hold_case(bt,false);hold_case(bt,true);counterexample(bt);
    let mut stats=[0;4];
    for m in 1..=ALL {enumerate(m,m,&mut Vec::new(),&mut stats);}
    println!("contexts {} reveals {} supply tests {} losses {}",stats[0],stats[1],stats[2],stats[3]);
}

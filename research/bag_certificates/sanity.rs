#![allow(dead_code,unused_imports)]
include!("target/time_direct.rs");
include!("direct.rs");
fn main() {
    let mut seed=127u32;
    let mut bits=||{seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;seed};
    let bt=BitSrsTables::new(&FastShapeTable::jstris_180());
    let mut direct_hit=0;let mut positive=0;let mut fallback=0;let mut rescued=0;
    let mut scratch=vec![];let mut reference=vec![];
    for i in 0..20000 {
        let mut cap=SrsCap{rows:[0;MAX_SRS_CAP],len:0};
        if i<1023 {cap.rows[0]=i;cap.len=u8::from(i!=0);}
        else {
            let h=bits() as usize%20+1;
            let open=if i%3==0 {7<<(bits()%8)} else {0};
            for j in 0..h {
                let mut row=(bits()%1023) as u16;
                if i%2==0 {row&=bits() as u16;}
                cap.rows[j]=row&!open;
                if cap.rows[j]>0 {cap.len=(j+1) as u8;}
            }
        }
        for p in 0..7 {for h in 0..10 {
            scratch.clear();reference.clear();
            reference.push(cap);scratch.push(cap);
            let base=expand_bitboard_into_arena(&bt,&cap,h,p,false,&mut reference);
            let emitted=direct(&bt,&cap,h,p,&mut scratch);
            if let Some(x)=emitted {
                direct_hit+=1;
                if x.1>x.0 {positive+=1;}
                assert_eq!(x,base);assert!(reference==scratch);
            } else {
                fallback+=1;
                assert!(cap==scratch[0] && scratch.len()==1);
                if base.1>base.0 {rescued+=1;}
            }
        }}
    }
    println!("dig-only direct {direct_hit} nonempty {positive} fallback {fallback} nonempty {rescued}");
}

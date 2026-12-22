#![allow(dead_code,unused_imports)]
include!("target/time_engine.rs");
use blockfish::decision::{Engine,Strategy};
#[repr(C)]
struct Stamp {s:i64,ns:i64}
extern "C" {fn clock_gettime(which:i32,t:*mut Stamp)->i32;}
fn cpu()->i64 {
    let mut t=Stamp{s:0,ns:0};
    assert_eq!(unsafe{clock_gettime(3,&mut t)},0); // Linux CLOCK_THREAD_CPUTIME_ID
    t.s*1_000_000_000+t.ns
}
#[derive(Deserialize)]
struct Step {observation:Observation,decision:serde_json::Value}
fn main() {
    let bt=BitSrsTables::new(&FastShapeTable::jstris_180());
    // stateless, persistent physics, stock, aligned at 8192. Also
    // stock and aligned at 4096 and 16384, rotated in each target.
    let arms=[("Cold",8192),("Physics",8192),("Stock",8192),("Aligned",8192),
        ("Stock",4096),("Aligned",4096),("Stock",16384),("Aligned",16384)];
    println!("seed,target,order,mode,budget,prod,stop,calls,nodes,cpu_ns,saved_ns,peak_ns,peak_pair_ns");
    for (game,file) in env::args().skip(1).enumerate(){
        let mut lines=std::fs::read_to_string(file).unwrap().lines().map(str::to_owned).collect::<Vec<_>>();
        let result:TraceLine=serde_json::from_str(&lines.pop().unwrap()).unwrap();
        let seed=result.seed.unwrap();
        let data:Vec<Step>=lines.iter().map(|s|serde_json::from_str(s).unwrap()).collect();
        let mut eng=Engine::new(Strategy::WideV2).unwrap();
        let mut wide=vec![0;data.len()];
        for (q,target) in [159,161].into_iter().enumerate() {
            let bound=Bound{target};
            let prod=data.iter().position(|s|bound.should_stop(&s.observation).unwrap()).unwrap();
            let active:Vec<usize>=(0..prod).filter(|&i| {
                let obs=&data[i].observation;
                bound.supply_upper(obs).unwrap()<=obs.remaining+2
            }).collect();
            let mut reports=vec![];
            for rank in 0..arms.len(){
                let (mode,budget)=arms[(rank+game+4*q)%arms.len()];
                let mut cache=GameCache::new(target);
                cache.align=mode=="Aligned";
                let mut total=0;
                let mut stop=prod;
                let mut calls=vec![];
                for &i in &active {
                    // Charge table clears, exclude allocation, mode selection
                    // and result bookkeeping. Identical boundary for all arms.
                    let start=cpu();
                    if mode=="Cold" {cache.clear(target);}
                    if mode=="Physics" {cache.failed.clear();}
                    let (out,n)=run_inc_srs(&bt,&data[i].observation,target,budget,&mut cache);
                    let dt=cpu()-start;
                    calls.push((i,dt));total+=n;
                    if out==Outcome::ProvedFalse {stop=i; break;}
                }
                reports.push((rank,mode,budget,stop,total,calls));
            }
            for (rank,mode,budget,stop,nodes,calls) in reports {
                let mut peak=0;let mut combo=0;let mut cost=0;
                for &(i,ns) in &calls {
                    peak=peak.max(ns);cost+=ns;
                    if i<stop && wide[i]==0 {wide[i]=measure(&mut eng,&data[i]);}
                    combo=combo.max(ns+if i<stop {wide[i]} else {0});
                }
                let mut saved=0;
                for i in stop..prod {
                    if wide[i]==0 {wide[i]=measure(&mut eng,&data[i]);}
                    saved+=wide[i];
                }
                let len=calls.len();
                println!("{seed},{target},{rank},{mode},{budget},{prod},{stop},{len},{nodes},{cost},{saved},{peak},{combo}");
            }
        }
    }
}
fn measure(e:&mut Engine,s:&Step)->i64 {
    let start=cpu();
    let r=e.decide(&s.observation,None).unwrap();
    let dt=cpu()-start;
    assert_eq!(serde_json::to_value(r).unwrap(),s.decision);
    dt
}

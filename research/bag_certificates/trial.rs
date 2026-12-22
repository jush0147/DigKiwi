// Four arms on identical, complete wide_v2 trajectories. CPU recorded
// only for the query and the replayed wide decisions it would avoid.
#![allow(dead_code,unused_imports)]
include!("target/time_direct.rs");
include!("direct.rs");
use blockfish::decision::{Engine,Strategy};
#[repr(C)]
struct Stamp {s:i64,ns:i64}
extern "C" {fn clock_gettime(which:i32,t:*mut Stamp)->i32;}
fn cpu()->i64 {
    let mut t=Stamp{s:0,ns:0};
    assert_eq!(unsafe{clock_gettime(3,&mut t)},0);
    t.s*1_000_000_000+t.ns
}
#[derive(Deserialize)]
struct Step {observation:Observation,decision:serde_json::Value}
fn main() {
    let bt=BitSrsTables::new(&FastShapeTable::jstris_180());
    let arms=["Stock","Aligned","Direct","Both"];
    let mut events=File::create("target/calls.csv").unwrap();
    writeln!(events,"seed,target,mode,lock,outcome,nodes,cpu_ns").unwrap();
    println!("seed,status,pieces,target,order,mode,prod,stop,calls,nodes,cpu_ns,saved_ns,peak_ns,checks,false_stops");
    for (game,file) in env::args().skip(1).enumerate(){
        let mut lines=std::fs::read_to_string(file).unwrap().lines().map(str::to_owned).collect::<Vec<_>>();
        let result:TraceLine=serde_json::from_str(&lines.pop().unwrap()).unwrap();
        let seed=result.seed.unwrap();let status=result.status.unwrap();let pieces=result.pieces.unwrap();
        let data:Vec<Step>=lines.iter().map(|s|serde_json::from_str(s).unwrap()).collect();
        let mut eng=Engine::new(Strategy::WideV2).unwrap();
        let mut wide=vec![0;data.len()];
        for (q,target) in [159,161,0].into_iter().enumerate() {
            if target==0 && status!="finish" {continue;}
            let goal=if target==0 {pieces} else {target};
            let bound=Bound{target:goal};
            let prod=if target==0 {data.len()} else {
                data.iter().position(|s|bound.should_stop(&s.observation).unwrap()).unwrap_or(data.len())};
            let active:Vec<usize>=(0..prod).filter(|&i| {
                let obs=&data[i].observation;
                bound.supply_upper(obs).unwrap()<=obs.remaining+2
            }).collect();
            let mut reports=vec![];
            for rank in 0..4 {
                let mode=arms[(rank+game+2*q)%4];
                let mut cache=GameCache::new(goal);
                cache.align=mode=="Aligned" || mode=="Both";
                if mode=="Direct" || mode=="Both" {cache.shortcut=2;}
                let mut total=0;let mut bad=0;
                let mut stop=prod;
                let mut calls=vec![];
                for &i in &active {
                    let start=cpu();
                    let (out,n)=run_inc_srs(&bt,&data[i].observation,goal,4096,&mut cache);
                    let dt=cpu()-start;
                    calls.push((i,dt,n,out));total+=n;
                    if out==Outcome::ProvedFalse {
                        if status=="finish" && goal>=pieces {bad+=1;}
                        if target!=0 {stop=i;break;}
                    }
                }
                reports.push((rank,mode,stop,total,calls,bad));
            }
            for (rank,mode,stop,nodes,calls,bad) in reports {
                let mut peak=0; let mut cost=0;
                for &(i,ns,n,out) in &calls {
                    peak=peak.max(ns);cost+=ns;
                    writeln!(events,"{seed},{target},{mode},{i},{out:?},{n},{ns}").unwrap();
                }
                let mut saved=0;
                for i in stop..prod {
                    let s=&data[i];
                    if wide[i]==0 {
                        let start=cpu();
                        let r=eng.decide(&s.observation,None).unwrap();
                        wide[i]=cpu()-start;
                        assert_eq!(serde_json::to_value(r).unwrap(),s.decision);
                        writeln!(events,"{seed},-1,Wide,{i},Play,0,{}",wide[i]).unwrap();
                    }
                    saved+=wide[i];
                }
                let len=calls.len();let checks=if target==0 {len}else{0};
                println!("{seed},{status},{pieces},{target},{rank},{mode},{prod},{stop},{len},{nodes},{cost},{saved},{peak},{checks},{bad}");
            }
        }
    }
}

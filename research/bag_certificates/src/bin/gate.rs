#![allow(dead_code,unused_imports)]
include!("../../target/gate.rs");
fn main(){
    let bt=BitSrsTables::new(&FastShapeTable::jstris_180());
    println!("seed,target,gate,stop,at_return,calls,nodes,hit_ret,hit_other");
    let mut log=File::create("target/gate_calls.csv").unwrap();
    writeln!(log,"seed,target,gate,lock,g,remaining,epoch,at_return,extra_hits,outcome,nodes,probe").unwrap();
    for file in env::args().skip(1) {
        let mut data:Vec<TraceLine>=BufReader::new(File::open(file).unwrap()).lines().map(|l|serde_json::from_str(&l.unwrap()).unwrap()).collect();
        let seed=data.pop().unwrap().seed.unwrap();
        for target in [159,161]{
            let bound=Bound{target};
            let mut cases=vec![];
            let mut prod=data.len();
            let mut prior=9;
            let mut epoch=0;
            // Selected after the first gate run. Re-evaluate only the
            // interacting stop under a larger budget, leaving history intact.
            let probe=match (target,seed.as_str()) {
                (159,"16462594726098985187")=>Some(130),
                (159,"7822461489662632519")=>Some(109),
                _=>None
            };
            for (i,r) in data.iter().enumerate(){
                let o=r.observation.as_ref().unwrap();
                let filled=o.garbage_rows==9 && prior<9;
                if filled {epoch+=1;assert_eq!(o.remaining,data[i-1].observation.as_ref().unwrap().remaining);}
                prior=o.garbage_rows;
                if bound.should_stop(o).unwrap(){prod=i;break;}
                if bound.supply_upper(o).unwrap()<=o.remaining+2 {cases.push((o,filled,epoch));}
            }
            for gate in ["never","return","other","always","cut_stock","cut_aligned","once"] {
                let mut c=GameCache::new(target);c.align=true;
                let (mut stop,mut at,mut calls,mut nodes,mut hits)=(prod,0,0,0,[0,0]);
                let mut last=0;
                for &(obs,filled,epoch) in &cases {
                    if (epoch!=last && gate.starts_with("cut_")) || gate=="once" {
                        c.failed.clear(); c.extra.clear();
                    }
                    last=epoch;
                    c.gate=gate=="cut_aligned" || gate=="always" || (gate=="return" && filled) || (gate=="other" && !filled);
                    c.hits=0;
                    let mut required=0;
                    if probe==Some(obs.locked) {
                        let (result,need)=run_inc_srs(&bt,obs,target,262144,&mut c.clone());
                        assert_eq!(result,Outcome::ProvedFalse);
                        required=need;
                    }
                    let (out,n)=run_inc_srs(&bt,obs,target,4096,&mut c);
                    writeln!(log,"{seed},{target},{gate},{},{},{},{epoch},{},{},{out:?},{n},{required}",
                             obs.locked,obs.garbage_rows,obs.remaining,filled as u8,c.hits).unwrap();
                    calls+=1;nodes+=n;
                    hits[filled as usize]+=usize::from(c.hits>0);
                    if out==Outcome::ProvedFalse {stop=obs.locked as usize; at=filled as usize;break;}
                }
                println!("{seed},{target},{gate},{stop},{at},{calls},{nodes},{},{}",hits[1],hits[0]);
            }
        }
    }
}

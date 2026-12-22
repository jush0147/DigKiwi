//! Compare ordered expansions at common roots, with no hash-only equality.
#![allow(dead_code, unused_imports)]
include!("../../target/filter.rs");

fn main() {
    let bt = BitSrsTables::new(&FastShapeTable::jstris_180());
    println!("seed,target,lock,mode,outcome,strong_outcome,nodes,strong_nodes,removed,retained,new_proofs");
    for file in env::args().skip(1) {
        let mut data: Vec<TraceLine> = BufReader::new(File::open(file).unwrap()).lines()
            .map(|l| serde_json::from_str(&l.unwrap()).unwrap()).collect();
        let seed = data.pop().unwrap().seed.unwrap();
        for target in [159,161] {
            let bound = Bound { target };
            let mut strong = GameCache::new(target);
            strong.gate = true;
            strong.align = true;
            let mut weak = ["never", "return", "other", "cut_stock", "cut_aligned", "once"]
                .map(|name| (name, GameCache::new(target)));
            let mut prior = 9;
            for row in &data {
                let obs = row.observation.as_ref().unwrap();
                let at_return = prior < 9 && obs.garbage_rows == 9;
                prior = obs.garbage_rows;
                if bound.should_stop(obs).unwrap() { break; }
                if at_return {
                    for (name, cache) in &mut weak {
                        if name.starts_with("cut_") { cache.clear(target); }
                    }
                }
                if bound.supply_upper(obs).unwrap() > obs.remaining + 2 { continue; }
                let before = strong.extra.clone();
                strong.visits.clear();
                let (answer, count) = run_inc_srs(&bt, obs, target, 4096, &mut strong);
                assert_eq!(count, strong.visits.len());
                for (name, c) in &mut weak {
                    if *name == "once" { c.clear(target); }
                    c.align = true;
                    c.gate = *name == "cut_aligned" || (*name == "return" && at_return)
                          || (*name == "other" && !at_return);
                    c.visits.clear();
                    let start = c.extra.len();
                    let (out, n) = run_inc_srs(&bt, obs, target, 4096, c);
                    assert_eq!(n, c.visits.len());
                    assert!(count <= n);
                    let mut keep = 0;
                    for key in &c.visits {
                        if !before.contains(key) {
                            assert!(strong.visits.get(keep) == Some(key),
                                "expansion mismatch {seed} {target} {} {name} {keep}", obs.locked);
                            keep += 1;
                        }
                    }
                    if out != Outcome::Exhausted {
                        assert_eq!(out, answer);
                        assert_eq!(keep, count);
                    }
                    assert!(c.extra.is_subset(&strong.extra));
                    println!("{seed},{target},{},{name},{out:?},{answer:?},{n},{count},{},{keep},{}",
                             obs.locked, n-keep, c.extra.len()-start);
                }
                if answer == Outcome::ProvedFalse { break; }
            }
        }
    }
}

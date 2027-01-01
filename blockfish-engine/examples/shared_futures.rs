//! shared_futures THREADS < boards-all     Trials of #411 in the very futures of the main search (V2 Wide 48 Net), for every candidate lock: seed, lock number, then place:word:off=, place:in= and
//! place:behind= with one number a future. Lines without a full list of the locks are marked `none`. Offline, boards of `research/second`.
use blockfish::decision::{Engine, SteadySpend, Strategy};
use std::{io::BufRead, sync::Mutex};
fn main() {
    let threads: usize = std::env::args().nth(1).unwrap().parse().unwrap();
    let lines = Mutex::new(std::io::stdin().lock().lines().map(|x| x.unwrap()).collect::<Vec<_>>().into_iter());
    std::thread::scope(|s| {
        for _ in 0..threads {
            s.spawn(|| {
                let mut e = Engine::new(Strategy::WideV2).unwrap();
                e.sample(4, 1);
                e.even();
                e.learn();
                e.fill();
                e.steady(SteadySpend::CHEAP);
                loop {
                    let Some(l) = lines.lock().unwrap().next() else { break };
                    let p: Vec<&str> = l.split('\t').collect();
                    let list: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| { let v: Vec<&str> = x.split(',').collect(); (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1") }).collect();
                    let salt = p[0].parse::<u64>().unwrap().wrapping_mul(0xd1342543de82ef95) ^ p[1].parse::<u64>().unwrap() ^ 0x243f6a8885a308d3;
                    let mut out = format!("{}\t{}", p[0], p[1]);
                    match e.shared(&serde_json::from_str(p[4]).unwrap(), &list, salt) {
                        None => out += "\tnone",
                        Some(x) => for (j, (word, v)) in x.iter().enumerate() {
                            out += &format!("\t{j}:word={word:.3}");
                            for (i, how) in ["off", "in", "behind"].iter().enumerate() {
                                out += &format!("\t{j}:{how}={}", v.iter().map(|v| format!("{:.3}", v[i])).collect::<Vec<_>>().join(","))
                            }
                        }
                    }
                    println!("{out}")
                }
            });
        }
    })
}

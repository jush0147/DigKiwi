//! trial_even FIRST:LAST THREADS none|inner|outer|both|each|inner-each < boards-all     Trials of #411 for every candidate lock in the futures of `second_sight` (SALT as there), with the halves of Neon's
//! `even_steady` (#433), and `each`, where every unseen piece is spread like its first: seed, lock number, then cheap:4:off:place=costs (the luck of the reveals taken off) and cheap:4:in:place=costs (left in), in rows. Offline.
use blockfish::decision::{Engine, SteadySpread, Strategy};
use std::{io::BufRead, sync::Mutex};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (from, to) = a[0].split_once(':').map(|x| (x.0.parse::<u64>().unwrap(), x.1.parse::<u64>().unwrap())).unwrap();
    assert!(["none", "inner", "outer", "both", "each", "inner-each"].contains(&a[2].as_str()));
    let salt = 0x452821e638d01377 ^ std::env::var("SALT").map_or(0, |x| x.parse::<u64>().unwrap() << 40);
    let lines = Mutex::new(std::io::stdin().lock().lines().map(|x| x.unwrap()).collect::<Vec<_>>().into_iter());
    std::thread::scope(|s| {
        for _ in 0..a[1].parse().unwrap() {
            s.spawn(|| {
                let mut e = Engine::new(Strategy::WideV2).unwrap();
                e.sample(4, 1);
                e.learn();
                let mut t = e.bench(a[2].starts_with("inner") || a[2] == "both", if a[2].ends_with("each") { SteadySpread::Each } else if a[2] == "outer" || a[2] == "both" { SteadySpread::First } else { SteadySpread::No }).unwrap();
                loop {
                    let Some(l) = lines.lock().unwrap().next() else { break };
                    let p: Vec<&str> = l.split('\t').collect();
                    let list: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| { let v: Vec<&str> = x.split(',').collect(); (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1") }).collect();
                    let mut out = format!("{}\t{}", p[0], p[1]);
                    for (j, c) in t.both(&serde_json::from_str(p[4]).unwrap(), &list, from..to, salt).iter().enumerate() {
                        for (i, how) in ["off", "in"].iter().enumerate() {
                            out += &format!("\tcheap:4:{how}:{j}={}", c.iter().map(|v| format!("{:.3}", v[i])).collect::<Vec<_>>().join(","))
                        }
                    }
                    println!("{out}")
                }
            });
        }
    })
}

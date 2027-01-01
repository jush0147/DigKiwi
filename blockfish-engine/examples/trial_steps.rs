//! trial_steps FIRST:LAST THREADS none|inner|outer|both|each|inner-each < boards-all     As `trial_even`, but with every step of each trial, for `research/luck_recipe`: seed, lock number, then place=trial;trial;.. with
//! a trial = dug,piece luck,hole luck,look of every lock, and the price of the end, in thousandths of a row.
//! FORM=locks:wide:narrow:worlds:ahead:last:luck:top:end:full:lite plays the trials out another way (the cheap one is 4:64:24:4:9:16:8:2:32:8:7). Offline.
use blockfish::decision::{Engine, SteadySpread, Strategy};
use std::{convert::TryInto, io::BufRead, sync::Mutex};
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
                let outer = if a[2].ends_with("each") { SteadySpread::Each } else if a[2] == "outer" || a[2] == "both" { SteadySpread::First } else { SteadySpread::No };
                let mut t = match std::env::var("FORM") {
                    Ok(x) => e.bench_form(x.split(':').map(|x| x.parse().unwrap()).collect::<Vec<_>>().try_into().unwrap(), outer),
                    _ => e.bench(a[2].starts_with("inner") || a[2] == "both", outer),
                }
                .unwrap();
                loop {
                    let Some(l) = lines.lock().unwrap().next() else { break };
                    let p: Vec<&str> = l.split('\t').collect();
                    let list: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| { let v: Vec<&str> = x.split(',').collect(); (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1") }).collect();
                    let mut out = format!("{}\t{}", p[0], p[1]);
                    for (j, c) in t.steps(&serde_json::from_str(p[4]).unwrap(), &list, from..to, salt).iter().enumerate() {
                        let one = |x: &Vec<[f64; 4]>| {
                            let n = x.len() - 1;
                            let m = |v: f64| format!("{}", (v * 1000.).round() as i64);
                            x[..n].iter().map(|s| format!("{},{},{},{}", s[0], m(s[1]), m(s[2]), m(s[3]))).chain([m(x[n][0])]).collect::<Vec<_>>().join(",")
                        };
                        out += &format!("\t{j}={}", c.iter().map(|x| one(&x.1)).collect::<Vec<_>>().join(";"))
                    }
                    println!("{out}")
                }
            });
        }
    })
}

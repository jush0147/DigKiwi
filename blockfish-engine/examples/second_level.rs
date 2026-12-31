//! second_level LOCKS FUTURES THREADS FOLLOWER.. < boards     Is a lock that looks better in trials still better when a stronger player plays the game on?
//! A line of BOARDS: seed, lock number, first locks (board, Hold, dug, V2 Wide's word), the place of the one that was best in the 48 futures of #212, what the
//! player sees. V2 Wide's own lock, that one and the one that the player of #411 chooses are played on for LOCKS more locks in FUTURES new futures, the
//! same for every lock and FOLLOWER: `quick` (V2 Wide with 12 futures and narrow beams), `net` (V2 Wide 48 Net) or `trials` (the player of #411).
//! seed, lock number, place of #411's lock, then FOLLOWER:place=costs in rows, the luck of the reveals taken off. SALT=n deals other futures. ALL=1: the locks named in a sixth column
//! and that of #411 are played on, V2 Wide's own among them, not only these three.
use blockfish::decision::{Engine, SteadyForm, SteadySpend, Strategy, USUAL};
use std::{io::BufRead, sync::Mutex, time::Instant};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (locks, futures, threads): (usize, u64, usize) = (a[0].parse().unwrap(), a[1].parse().unwrap(), a[2].parse().unwrap());
    let form = SteadyForm { locks, ..USUAL };
    let salt = 0x452821e638d01377 ^ std::env::var("SALT").map_or(0, |x| x.parse::<u64>().unwrap() << 40);
    let all = std::env::var_os("ALL").is_some();
    let lines = Mutex::new(std::io::stdin().lock().lines().map(|x| x.unwrap()).collect::<Vec<_>>().into_iter());
    let spent = Mutex::new(vec![(0u64, 0.); a.len() - 3]);
    std::thread::scope(|s| {
        for _ in 0..threads {
            s.spawn(|| {
                let mut e = Engine::new(Strategy::WideV2).unwrap();
                e.sample(4, 1);
                e.learn();
                let mut tables: Vec<_> = a[3..].iter().map(|x| match x.as_str() {
                    "quick" => e.steady_table(form, None),
                    "net" => e.steady_table_by(form, false),
                    "trials" => e.steady_table_by(form, true),
                    _ => panic!("follower"),
                }).collect();
                e.steady(SteadySpend::CHEAP);
                loop {
                    let Some(l) = lines.lock().unwrap().next() else { break };
                    let p: Vec<&str> = l.split('\t').collect();
                    let list: Vec<(u64, u8, bool, f64)> = p[2].split(';').map(|x| {
                        let v: Vec<&str> = x.split(',').collect();
                        (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1", v[3].parse().unwrap())
                    }).collect();
                    let o = serde_json::from_str(p[4]).unwrap();
                    let own = e.steady_player().choice(&o, &list, 0x13198a2e03707344).0;
                    let mut some = if all { p[5].split(',').map(|x| x.parse().unwrap()).chain([own]).collect() } else { vec![0, p[3].parse().unwrap(), own] };
                    some.sort();
                    some.dedup();
                    let mut out = format!("{}\t{}\t{own}", p[0], p[1]);
                    if some.len() > 1 {
                        for (i, t) in tables.iter_mut().enumerate() {
                            let start = Instant::now();
                            let short: Vec<_> = some.iter().map(|&k| (list[k].0, list[k].1, list[k].2)).collect();
                            let c = t.costs(&o, &short, 0..futures, salt);
                            for (k, c) in some.iter().zip(c) {
                                let c: Vec<String> = c.iter().map(|v| format!("{v:.4}")).collect();
                                out += &format!("\t{}:{k}={}", a[3 + i], c.join(","))
                            }
                            let mut x = spent.lock().unwrap();
                            x[i].0 += some.len() as u64 * futures;
                            x[i].1 += start.elapsed().as_secs_f64()
                        }
                    }
                    println!("{out}")
                }
            });
        }
    });
    for (n, (k, t)) in a[3..].iter().zip(spent.into_inner().unwrap()) {
        eprintln!("{n}: {k} plays, {:.3} s each on one thread", t / k as f64)
    }
}

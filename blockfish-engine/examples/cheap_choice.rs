//! cheap_choice SPEC < boards     What the slow player picks on measured boards (seed, lock, first locks, observation): seed, lock, its place in the list, plays, seconds. SPEC as in `cheap_games`.
use blockfish::decision::{Engine, SteadySpend, Strategy};
use std::{io::BufRead, time::Instant};
fn main() {
    let v: Vec<f64> = std::env::args().nth(1).unwrap().split(':').map(|x| x.parse().unwrap()).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.learn();
    e.steady(SteadySpend { most: v[0] as usize, step: v[1] as usize, cap: v[2] as usize, least: v[3], ms: v[4] as u64, threads: 1, until: v[5] as u16, from: v[6] as u16, cheap: v.get(7) == Some(&1.) });
    for l in std::io::stdin().lock().lines() {
        let l = l.unwrap();
        let p: Vec<&str> = l.split('\t').collect();
        let list: Vec<(u64, u8, bool, f64)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1", v[3].parse().unwrap())
        }).collect();
        let salt = p[0].parse::<u64>().unwrap().wrapping_mul(0x9e3779b97f4a7c15) ^ p[1].parse::<u64>().unwrap() << 32 ^ 0x6a09e667f3bcc909;
        let t = Instant::now();
        let (i, n) = e.steady_player().choice(&serde_json::from_str(p[3]).unwrap(), &list, salt);
        println!("{}\t{}\t{i}\t{n}\t{:.4}", p[0], p[1], t.elapsed().as_secs_f64())
    }
}

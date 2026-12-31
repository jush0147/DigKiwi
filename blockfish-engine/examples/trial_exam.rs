//! trial_exam ARMS.. < exam boards     How often a player picks each lock of a board, over many draws of all its imagined futures.
//! ARMS: name:times:learned(0/1):even(0/1):trial(0/1):which futures of the trial are even(0-7):draws. A line a board: seed, lock, the measured locks, the observation, then for each arm `name=ms count*decision|count*decision..`.
//! Only public information goes in; no game is played.
use blockfish::{ai::kite::{DRAW, TRIAL_EVEN}, decision::{Engine, Observation, Strategy}};
use std::{collections::BTreeMap, io::{BufRead, Write}, sync::atomic::Ordering::Relaxed, time::Instant};
fn main() {
    let threads = std::env::var("THREADS").map_or(1, |x| x.parse().unwrap());
    let mut arms: Vec<(String, Engine, u64, u64)> = std::env::args().skip(1).map(|a| {
        let f: Vec<&str> = a.split(':').collect();
        let mut e = Engine::new(Strategy::WideV2).unwrap();
        e.sample(f[1].parse().unwrap(), threads);
        if f[2] == "1" { e.learn() }
        if f[3] == "1" { e.even() }
        e.set_selective_v2(f[4] == "1");
        (f[0].into(), e, f[5].parse().unwrap(), f[6].parse().unwrap())
    }).collect();
    let out = std::io::stdout();
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        if !p[2].contains(';') { continue }
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        let mut line = p[..4].join("\t");
        for (n, e, even, draws) in &mut arms {
            TRIAL_EVEN.store(*even, Relaxed);
            let (t, mut seen) = (Instant::now(), BTreeMap::new());
            for d in 0..*draws {
                DRAW.store(d, Relaxed);
                *seen.entry(serde_json::to_string(&e.decide(&o, None).unwrap()).unwrap()).or_insert(0) += 1
            }
            let ms = t.elapsed().as_secs_f64() * 1000. / *draws as f64;
            line += &format!("\t{n}={ms:.1} {}", seen.iter().map(|(d, c)| format!("{c}*{d}")).collect::<Vec<_>>().join("|"))
        }
        writeln!(out.lock(), "{line}").unwrap()
    }
}

//! patient_probe LINE TARGET THREADS MS [EARLY] < boards.jsonl     The lock and the milliseconds for every board, as `row,column,rotation,piece ms`.
use blockfish::decision::{Decision, Engine, Observation, Strategy};
use std::{io::BufRead, time::{Duration, Instant}};
fn main() {
    let a: Vec<u64> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, a[2] as usize);
    e.learn();
    if a[0] > 0 {
        e.patience(a[0] as u16, a[1] as u16, a[2] as usize, Duration::from_millis(a[3]), a.get(4) == Some(&1))
    }
    for line in std::io::stdin().lock().lines() {
        let o: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let t = Instant::now();
        match e.decide(&o, None).unwrap() {
            Decision::Play { piece, row, column, rotation, .. } => println!("{row},{column},{rotation},{piece} {:.0}", t.elapsed().as_secs_f64() * 1000.),
            d => println!("{d:?}"),
        }
    }
}

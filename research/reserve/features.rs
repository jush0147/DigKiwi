//! Offline feature RPC. No trajectories, real future draws or labels.
use blockfish::{ai::kite::Pilot, decision::Observation};
use serde::Deserialize;
use std::io::{self, BufRead};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct After {
    observation: Observation,
    swap: bool,
    dig: usize,
    cap: [u16; 6],
}

fn main() {
    let mut p = Pilot::new(false);
    for line in io::stdin().lock().lines() {
        let r: After = serde_json::from_str(&line.unwrap()).unwrap();
        let x = p.reserve_features(&r.observation, r.swap, r.dig, r.cap);
        println!("{}", serde_json::to_string(&x).unwrap());
    }
}

// Only public snapshots enter the three unmodified policies.
use blockfish::decision::{Engine, Observation, Strategy};
use std::io::{self, BufRead};

fn main() {
    let mut engines = [Strategy::Kite, Strategy::Tilt, Strategy::Flux]
        .map(|s| Engine::new(s).unwrap());
    for line in io::stdin().lock().lines() {
        let observation: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let actions: Vec<_> = engines.iter_mut()
            .map(|e| e.decide(&observation, None).unwrap()).collect();
        println!("{}", serde_json::to_string(&actions).unwrap());
    }
}

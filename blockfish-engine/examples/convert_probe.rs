//! Offline export. The policy receives no replay metadata.
use blockfish::decision::{Engine, Observation, Strategy};
use std::io::{self, BufRead};

fn main() {
    let mut engine = Engine::new(Strategy::Convert).unwrap();
    for line in io::stdin().lock().lines() {
        let o: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let before = std::time::Instant::now();
        let play = engine.decide(&o, None).unwrap();
        println!(
            "{}",
            serde_json::json!([
                play,
                engine.allocation(),
                engine.alternative(),
                before.elapsed().as_micros() as u64
            ])
        );
    }
}

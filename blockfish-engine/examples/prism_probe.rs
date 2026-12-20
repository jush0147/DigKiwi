//! Diagnostic only. Input is identical to digkiwi-decide.
use blockfish::decision::{Engine, Observation, Strategy};
use std::io::{self, BufRead};

fn main() {
    let mut engine = Engine::new(Strategy::Prism).unwrap();
    for line in io::stdin().lock().lines() {
        let o: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let play = engine.decide(&o, None).unwrap();
        println!(
            "{}",
            serde_json::json!([play, engine.prism_log(), engine.allocation()])
        );
    }
}

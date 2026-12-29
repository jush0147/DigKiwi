// Only standard public snapshots cross into the decision process.
use blockfish::decision::{Engine, Observation, Strategy};
use std::io::{self, BufRead};
fn main() {
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    for line in io::stdin().lock().lines() {
        let obs: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let action = wide.decide(&obs, None).unwrap();
        println!("{}", serde_json::to_string(&action).unwrap());
    }
}

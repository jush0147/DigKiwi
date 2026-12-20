//! Public width-12 features for fitting the variable-horizon value models.
use blockfish::{ai::kite::Pilot, decision::Observation};
use std::io::{self, BufRead};
fn main() {
    let mut p = Pilot::new(false);
    for line in io::stdin().lock().lines() {
        let obs: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        println!(
            "{}",
            serde_json::to_string(&p.strata_features(&obs)).unwrap()
        );
    }
}

//! One public Observation per line. No environment input.
use blockfish::{
    ai::kite::{reach, Pilot},
    decision::Observation,
};
use std::io::{self, BufRead};
fn main() {
    let mut p = Pilot::new(false);
    let score = std::env::args().nth(1).as_deref() == Some("score");
    for line in io::stdin().lock().lines() {
        let obs: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let mut x = p.reach_features(&obs);
        if score {
            x = x.map(|v| vec![-v[120], reach::estimates(&v)[0], reach::estimates(&v)[1]]);
        }
        println!("{}", serde_json::to_string(&x).unwrap());
    }
}

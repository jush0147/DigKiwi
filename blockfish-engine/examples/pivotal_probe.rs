//! Trace allocation on an isolated observation with no simulator input.
use blockfish::decision::{Engine, Observation};
use serde_json::json;
use std::io::{self, BufRead};
use std::time::Instant;
fn main() {
    let mut engines: Vec<_> = std::env::args()
        .skip(1)
        .map(|a| {
            let e = Engine::new(a.parse().unwrap()).unwrap();
            (a, e)
        })
        .collect();
    for line in io::stdin().lock().lines() {
        let o: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let mut record = json!({});
        for (name, e) in engines.iter_mut() {
            let begin = Instant::now();
            let d = e.decide(&o, None).unwrap();
            let us = begin.elapsed().as_micros() as u64;
            record[&*name] =
                json!({"decision":d,"us":us,"work":e.allocation(),"other":e.alternative()});
        }
        println!("{}", record);
    }
}

//! JSON Lines interface. An invalid request consumes one line and makes no move.
mod common;
use blockfish::decision::{Engine, Observation};
use serde_json::json;
use std::io::{self, BufRead, Write};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let opt = common::Options::parse(false)?;
    let mut engine = Engine::new(opt.strategy)?;
    engine.sample(opt.samples, opt.threads);
    if opt.leaf {
        engine.learn()
    }
    let mut out = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let response = match serde_json::from_str::<Observation>(&line?) {
            Ok(obs) => match engine.decide(&obs, opt.bound) {
                Ok(d) => json!(d),
                Err(e) => json!({"action":"error","message":e}),
            },
            Err(e) => json!({"action":"error","message":e.to_string()}),
        };
        writeln!(out, "{}", response)?;
        out.flush()?;
    }
    Ok(())
}

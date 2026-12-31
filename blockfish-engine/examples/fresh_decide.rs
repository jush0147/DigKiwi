//! fresh_decide NET WIDTH:CHANCE     A player of study fresh behind the interface of digkiwi-decide: one observation a line in, one decision a line out.
use blockfish::{ai::exit::Net, decision::{Engine, Strategy}};
use std::{io::{BufRead, Write}, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (w, c) = a[1].split_once(':').unwrap();
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    engine.set_exit(Arc::new(Net::open(&a[0])), Some((w.parse().unwrap(), c.parse().unwrap())));
    for l in std::io::stdin().lock().lines() {
        let d = engine.decide(&serde_json::from_str(&l.unwrap()).unwrap(), None).unwrap();
        println!("{}", serde_json::to_string(&d).unwrap());
        std::io::stdout().flush().unwrap()
    }
}

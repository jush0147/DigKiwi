//! lucky_probe NET TILT THREADS < boards.jsonl    As `patient_probe` of the console version: what the lucky player of step ten plays on every board.
use blockfish::{ai::{exit::{limit::{Slowly, Spend}, Net}, Quick}, decision::{Decision, Observation}};
use std::{io::BufRead, sync::Arc, time::Instant};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let x = Spend { most: 48, step: 6, cap: 150, least: 0.00001, ms: 0, threads: a[2].parse().unwrap(), until: 18 };
    let mut e = Slowly::lucky(&net, &quick, x, a[1].parse().unwrap());
    for line in std::io::stdin().lock().lines() {
        let o: Observation = serde_json::from_str(&line.unwrap()).unwrap();
        let t = Instant::now();
        match e.decide(&net, &o).unwrap() {
            Decision::Play { piece, row, column, rotation, .. } => println!("{row},{column},{rotation},{piece} {:.0}", t.elapsed().as_secs_f64() * 1000.),
            d => println!("{d:?}"),
        }
    }
}

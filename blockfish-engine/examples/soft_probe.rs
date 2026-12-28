//! soft_probe TILT WEIGHTS NET < lines of `lucky_boards`     The lock of the player that also listens to its own futures, as row,column,rotation,piece, and the
//! milliseconds on one thread. A tilt of 0 is the shipped player.
use blockfish::{ai::{exit::Net, kite, Quick}, decision::{Decision, Engine, Observation, Strategy}};
use std::{io::BufRead, sync::Arc, time::Instant};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    let quick = Quick::new(&a[2]).unwrap();
    let net = Arc::new(Net::open(&a[2]).hurry(&quick));
    e.set_exit(net.clone(), None);
    e.set_knobs(kite::Knobs { worlds: 4, refine: 999, light: true, ..Default::default() });
    e.hurry(&quick);
    if a[0] != "0" {
        e.set_soft(kite::soft(&a[0], &a[1]))
    }
    for line in std::io::stdin().lock().lines() {
        let o: Observation = serde_json::from_str(line.unwrap().split('\t').last().unwrap()).unwrap();
        let t = Instant::now();
        match e.decide(&o, None).unwrap() {
            Decision::Play { piece, row, column, rotation, .. } => println!("{row},{column},{rotation},{piece} {:.0}", t.elapsed().as_secs_f64() * 1000.),
            d => println!("{d:?}"),
        }
    }
}

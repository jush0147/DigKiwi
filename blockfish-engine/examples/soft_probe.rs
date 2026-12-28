//! soft_probe TILT WEIGHTS < lines of `lucky_boards`     The lock of the player that also listens to its own futures, as row,column,rotation,piece, and the
//! milliseconds on one thread. A tilt of 0 is the shipped player.
use blockfish::decision::{Decision, Engine, Observation, Strategy};
use std::{io::BufRead, time::Instant};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 1);
    e.learn();
    if a[0] != "0" {
        let v: Vec<f64> = a[1].split(',').map(|x| x.parse().unwrap()).collect();
        e.set_soft(Some((a[0].parse().unwrap(), std::array::from_fn(|c| std::array::from_fn(|i| v[4 * c + i])))))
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

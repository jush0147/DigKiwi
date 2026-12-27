//! clean NET TIMES [quick] < lines     What V2 Wide with 12 x TIMES futures says beforehand about its own lock and about the one it was made to play.
//! A line is: name, the ordinary board after its own lock, the one after the other, then the observation as JSON, with tabs between.
use blockfish::{ai::{exit::{said_of, Net, Planner}, kite}, decision::{Engine, Observation, Strategy}};
use std::io::BufRead;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    if a[0] != "none" {
        e.set_exit(std::sync::Arc::new(Net::open(&a[0])), None)
    }
    e.set_knobs(kite::Knobs { worlds: a[1].parse().unwrap(), refine: 999, ..Default::default() });
    if a.get(2).is_some() {
        e.hurry(&blockfish::ai::Quick::new(&a[0]).expect("not the shipped networks"))
    }
    let p = Planner::new(16, 0);
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let v: Vec<&str> = l.split('\t').collect();
        let o: Observation = serde_json::from_str(v[3]).unwrap();
        match said_of(&mut e, &p, &o, &[v[1].parse().unwrap(), v[2].parse().unwrap()]) {
            Some(x) => println!("{},{}", v[0], x.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(",")),
            None => println!("{},,,", v[0]),
        }
    }
}

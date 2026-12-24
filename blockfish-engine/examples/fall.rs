//! fall NET PLAYER BOARDS TIMES FUTURES < seeds      PLAYER is NET:TIMES:REFINE as in rare
//! S,seed,board,shared depth,place of the wider lock in the stock order,cap,queue,bag,holes,then won per half: sum,squares (or -)
//! W,seed,board,world,gain,fall,handed,ranks
use blockfish::{ai::{exit::{fall::falls, Net}, kite::Knobs}, decision::{Engine, Strategy}};
use std::{io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::open(&a[0]);
    let who: Vec<&str> = a[1].split(':').collect();
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    if who[0] != "none" {
        engine.set_exit(Arc::new(Net::open(who[0])), None)
    }
    engine.set_knobs(Knobs { worlds: who[1].parse().unwrap(), refine: who[2].parse().unwrap(), ..Knobs::default() });
    let join = |v: Vec<String>| v.join(" ");
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        falls(&mut engine, &net, seed, a[2].parse().unwrap(), a[3].parse().unwrap(), a[4].parse().unwrap(), |x| {
            let won = x.won.map_or("-".into(), |w| w.iter().flatten().map(|v| format!("{v:.3}")).collect::<Vec<_>>().join(","));
            println!("S,{seed},{},{},{},{:x},{},{},{},{won}", x.board, x.trace.shared, x.place, x.cap, join(x.q.iter().map(|v| v.to_string()).collect()), x.bag, join(x.holes.iter().map(|v| v.to_string()).collect()));
            for (i, w) in x.trace.worlds.iter().enumerate() {
                println!("W,{seed},{},{i},{},{},{},{}", x.board, w.gain, w.fall, w.handed as u8, join(w.ranks.iter().map(|v| v.to_string()).collect()))
            }
        });
        println!("E,{seed}")
    }
}

//! fall_again NET PLAYER TIMES STRONG STOCK [FROM] < lines of `seed board board ..`
//! seed,board,cap,player (0 the wider narrow player, 1 the stock player),rows won by the wider beam's lock
use blockfish::{ai::{exit::{fall::again, Net}, kite::Knobs}, decision::{Engine, Strategy}};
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
    for line in std::io::stdin().lock().lines() {
        let x: Vec<u64> = line.unwrap().split_whitespace().map(|v| v.parse().unwrap()).collect();
        again(&mut engine, &net, x[0], &x[1..], a[2].parse().unwrap(), [3, 4].map(|i| a[i].parse().unwrap()), a.get(5).map_or(0, |x| x.parse().unwrap()), |board, cap, who, won| println!("{},{board},{cap:x},{who},{won:.4}", x[0]));
        println!("E,{}", x[0])
    }
}

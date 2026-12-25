//! spread_replay NET FROM TO < S lines of spread      V2 Wide with 48 worlds plays on from both locks, futures FROM..TO
//! seed,board,from,to, then for 10 and 20 locks the sums a, b, a*a, b*b, a*b, a = b
use blockfish::{ai::{exit::{spread::replay, Net}, kite::Knobs}, decision::{Engine, Strategy}};
use std::io::BufRead;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::open(&a[0]);
    let (from, to): (usize, usize) = (a[1].parse().unwrap(), a[2].parse().unwrap());
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    engine.set_knobs(Knobs { worlds: 4, refine: 0, ..Knobs::default() });
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let x: Vec<&str> = line.trim().split(',').collect();
        let list = |s: &str| s.split(' ').map(|v| v.parse().unwrap()).collect::<Vec<u8>>();
        let hex = |s: &str| u64::from_str_radix(s, 16).unwrap();
        let after = [8, 11].map(|i| (hex(x[i]), x[i + 1].parse().unwrap(), x[i + 2] == "1"));
        let (seed, board): (u64, u64) = (x[1].parse().unwrap(), x[2].parse().unwrap());
        let dice = |f: usize| seed.wrapping_mul(0xd1342543de82ef95) ^ (8 << 56 | board << 20 | f as u64).wrapping_mul(0x9fb21c651e98df25);
        let sums = replay(&mut engine, &net, hex(x[4]), list(x[5]), x[6].parse().unwrap(), &list(x[7]), after, dice, from..to);
        println!("{seed},{board},{from},{to},{}", sums.iter().flatten().map(|v| format!("{v:.3}")).collect::<Vec<_>>().join(","))
    }
    println!("E")
}

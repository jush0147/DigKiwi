//! second_deals FUTURES < boards     The futures that `second_level` deals (SALT as there): seed, lock number, then pieces:holes of each.
use blockfish::decision::{Engine, Strategy, USUAL};
use std::io::BufRead;
fn main() {
    let n: u64 = std::env::args().nth(1).unwrap().parse().unwrap();
    let salt = 0x452821e638d01377 ^ std::env::var("SALT").map_or(0, |x| x.parse::<u64>().unwrap() << 40);
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 1);
    e.learn();
    let t = e.steady_table(USUAL, None);
    for l in std::io::stdin().lock().lines() {
        let l = l.unwrap();
        let p: Vec<&str> = l.split('\t').collect();
        let v: Vec<String> = t.deals(&serde_json::from_str(p[4]).unwrap(), 0..n, salt).iter().map(|(q, h)| {
            let f = |x: &mut dyn Iterator<Item = u16>| x.map(|x| x.to_string()).collect::<String>();
            format!("{}:{}", f(&mut q.iter().map(|&x| x as u16)), f(&mut h.iter().copied()))
        }).collect();
        println!("{}\t{}\t{}", p[0], p[1], v.join(" "))
    }
}

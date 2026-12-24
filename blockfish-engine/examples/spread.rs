//! spread NET BOARDS NEAR BLOCKS WIDTH CHANCE < seeds
//! S,seed,board,screened gain,cap,queue,bag,holes,cap a,hand a,dig a,cap b,hand b,dig b
//! B,seed,board,block, then a,b,aa,bb,ab,equal summed over 64 futures at 10 and 20 locks
use blockfish::ai::exit::{spread::spread, Net};
use std::io::BufRead;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::open(&a[0]);
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        let join = |v: &[u8]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" ");
        let t = spread(&net, seed, a[1].parse().unwrap(), a[2].parse().unwrap(), a[3].parse().unwrap(), [a[4].parse().unwrap(), a[5].parse().unwrap()], |s, blocks| {
            let [x, y] = s.after;
            println!("S,{seed},{},{:.4},{:x},{},{},{},{:x},{},{},{:x},{},{}", s.board, s.screen, s.cap, join(&s.q), s.bag, join(&s.holes), x.0, x.1, x.2 as u8, y.0, y.1, y.2 as u8);
            for b in blocks {
                println!("B,{seed},{},{},{}", b.board, b.block, b.sums.iter().flatten().map(|v| format!("{v:.3}")).collect::<Vec<_>>().join(","))
            }
        });
        println!("E,{seed},{},{}", t[0], t[1]);
    }
}

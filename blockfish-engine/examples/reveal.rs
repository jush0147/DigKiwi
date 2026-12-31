//! reveal NET FROM:TO FUTURES MINUTES < seed     What an early look at new garbage is worth, see `limit::reveals`. Offline; every player sees only what a player may see.
//! One line a pair, tab-separated: seed, lock, rows of garbage in view, word of the lock that clears nothing less that of the one that clears a row, whether the other
//! digs, whether the two only differ in order, whether the first of them is the player's, both locks, the observation, then for each of the two locks its costs with the luck taken off and left in, in
//! thousandths of a row. The last line is `#`, the seed and the locks walked.
use blockfish::ai::{exit::{limit::reveals, Net}, Quick};
use std::{io::Write, sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let net = Arc::new(Net::open(&a[0]).hurry(&quick));
    let (from, to) = a[1].split_once(':').unwrap();
    let seed = std::io::read_to_string(std::io::stdin()).unwrap().trim().parse::<u64>().unwrap();
    let (start, end) = (Instant::now(), 60. * a[3].parse::<f64>().unwrap());
    let mut walked = 0;
    let out = std::io::stdout();
    reveals(&net, &quick, seed, (from.parse().unwrap(), to.parse().unwrap()), a[2].parse().unwrap(), |t, pair| {
        walked = t;
        if let Some(x) = pair {
            let list = |i: usize, k: usize| x.costs[i].iter().map(|c| format!("{:.0}", 1000. * c[k])).collect::<Vec<_>>().join(",");
            let tried = x.tried.map(|(c, h, d)| format!("{c},{h},{}", d as u8)).join(";");
            writeln!(out.lock(), "{seed}\t{}\t{}\t{:.4}\t{}\t{}\t{}\t{tried}\t{}\t{}\t{}\t{}\t{}", x.lock, x.seen.garbage_rows, x.gap, x.tried[1].2 as u8, x.same as u8, x.first as u8, serde_json::to_string(&x.seen).unwrap(), list(0, 0), list(0, 1), list(1, 0), list(1, 1)).unwrap()
        }
        start.elapsed().as_secs_f64() < end
    });
    writeln!(out.lock(), "#\t{seed}\t{walked}").unwrap()
}

//! headroom_settle NET WORLDS LOCKS < lines of `headroom_boards`     Does the price at the end of a play-out depend on how much garbage is in sight there?
//! V2 Wide of twelve futures plays on, and every stop is priced twice: by the rows in sight, and with garbage dealt on to nine rows.
//! One line a board: seed, lock, then every first lock: futures parted by semicolons, stops by slashes, `seen,full,rows` with costs in thousandths.
use blockfish::ai::exit::{limit::{followed_seen, Follower}, Net};
use std::{io::BufRead, sync::Arc};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (net, worlds, locks) = (Arc::new(Net::open(&a[0])), a[1].parse::<u64>().unwrap(), a[2].parse::<usize>().unwrap());
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let c = followed_seen(&net, Follower::Wide(1), locks, &serde_json::from_str(p[3]).unwrap(), &tried, worlds, 0x5bd1e9955bd1e995);
        let one = |f: &Vec<[f64; 3]>| f.iter().map(|x| format!("{:.0},{:.0},{}", 1000. * x[0], 1000. * x[1], x[2])).collect::<Vec<_>>().join("/");
        println!("{}\t{}\t{}", p[0], p[1], c.iter().map(|v| v.iter().map(one).collect::<Vec<_>>().join(";")).collect::<Vec<_>>().join("\t"))
    }
}

//! headroom_followed NET WORLDS LOCKS FOLLOWER.. < lines of `headroom_boards`     Words about the measured first locks from legal play by other
//! followers: `wN` is V2 Wide of 12 N futures, `WIDTH:AHEAD:THIN` the honest search of `headroom_honest`. One line a board: seed, lock, and for each
//! follower and every number D of locks played on `fNAME@D=mean cost,..` and `sNAME@D=spread between futures of the gap to the first lock,..`, in rows.
use blockfish::ai::exit::{limit::{followed, Follower}, Net};
use std::{io::BufRead, sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (net, worlds, locks) = (Arc::new(Net::open(&a[0])), a[1].parse::<u64>().unwrap(), a[2].parse::<usize>().unwrap());
    let set: Vec<Follower> = a[3..].iter().map(|x| {
        let v: Vec<usize> = x.trim_start_matches('w').split(':').map(|x| x.parse().unwrap()).collect();
        if x.starts_with('w') { Follower::Wide(v[0]) } else { Follower::Honest(v[0], v[1], v[2]) }
    }).collect();
    let mean = |v: &[f64]| v.iter().sum::<f64>() / v.len() as f64;
    let text = |v: Vec<f64>| v.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(",");
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let o = serde_json::from_str(p[3]).unwrap();
        let mut line = format!("{}\t{}", p[0], p[1]);
        for (who, name) in set.iter().zip(&a[3..]) {
            let t0 = Instant::now();
            let c = followed(&net, *who, locks, &o, &tried, worlds, 0x2545f4914f6cdd1d);
            for d in 0..=locks {
                line += &format!("\tf{name}@{d}={}", text(c.iter().map(|v| mean(&v.iter().map(|f| f[d]).collect::<Vec<_>>())).collect()));
                line += &format!("\ts{name}@{d}={}", text(c.iter().map(|v| {
                    let g: Vec<f64> = v.iter().zip(&c[0]).map(|(a, b)| a[d] - b[d]).collect();
                    let m = mean(&g);
                    mean(&g.iter().map(|x| (x - m).powi(2)).collect::<Vec<_>>()).sqrt()
                }).collect()))
            }
            eprintln!("{name}: {:.0} ms a lock and future", 1000. * t0.elapsed().as_secs_f64() / tried.len() as f64 / worlds as f64)
        }
        println!("{line}")
    }
}

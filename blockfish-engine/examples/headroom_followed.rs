//! headroom_followed NET WORLDS LOCKS FOLLOWER.. < lines of `headroom_boards`     Words about the measured first locks from legal play by other
//! followers: `wN` is V2 Wide of 12 N futures, `WIDTH:AHEAD:THIN` the honest search of `headroom_honest`, `sW:T:L:V:C` V2 Wide of twelve futures with
//! beams W and T wide, the luck read L wide and the last board by a look V:C. `fw` is `w1`. The last two run the shipped player's fast code. One line a board: seed, lock, and for each
//! follower and every number D of locks played on `fNAME@D=mean cost,..` and `sNAME@D=spread between futures of the gap to the first lock,..`, in rows.
//! SALT=n deals other futures, EACH=1 adds `eNAME@I=cost in every future,..` after LOCKS locks for the I-th first lock.
use blockfish::ai::{exit::{limit::{followed, followed_fast, Follower}, Net}, Quick};
use std::{io::BufRead, sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).map(|q| (Arc::new(Net::open(&a[0]).hurry(&q)), q));
    let (net, worlds, locks) = (Arc::new(Net::open(&a[0])), a[1].parse::<u64>().unwrap(), a[2].parse::<usize>().unwrap());
    let set: Vec<Follower> = a[3..].iter().map(|x| {
        if x == "fw" {
            return Follower::Wide(1);
        }
        let v: Vec<usize> = x.trim_start_matches(|c| c == 'w' || c == 's').split(':').map(|x| x.parse().unwrap()).collect();
        if x.starts_with('s') { Follower::Slim((v[0], v[1]), v[2], (v[3], v[4])) } else if x.starts_with('w') { Follower::Wide(v[0]) } else { Follower::Honest(v[0], v[1], v[2]) }
    }).collect();
    let salt = 0x2545f4914f6cdd1d ^ std::env::var("SALT").map_or(0, |x| x.parse::<u64>().unwrap() << 40);
    let each = std::env::var("EACH").is_ok();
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
            let c = if name.starts_with(['f', 's']) {
                let (net, quick) = quick.as_ref().expect("not the shipped networks");
                followed_fast(net, quick, *who, locks, &o, &tried, worlds, salt)
            } else {
                followed(&net, *who, locks, &o, &tried, worlds, salt)
            };
            for d in 0..=locks {
                line += &format!("\tf{name}@{d}={}", text(c.iter().map(|v| mean(&v.iter().map(|f| f[d]).collect::<Vec<_>>())).collect()));
                line += &format!("\ts{name}@{d}={}", text(c.iter().map(|v| {
                    let g: Vec<f64> = v.iter().zip(&c[0]).map(|(a, b)| a[d] - b[d]).collect();
                    let m = mean(&g);
                    mean(&g.iter().map(|x| (x - m).powi(2)).collect::<Vec<_>>()).sqrt()
                }).collect()))
            }
            for (i, v) in c.iter().enumerate().filter(|_| each) {
                line += &format!("\te{name}@{i}={}", text(v.iter().map(|f| f[locks]).collect()))
            }
            eprintln!("{name}: {:.0} ms a lock and future", 1000. * t0.elapsed().as_secs_f64() / tried.len() as f64 / worlds as f64)
        }
        println!("{line}")
    }
}

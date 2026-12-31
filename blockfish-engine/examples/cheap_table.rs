//! cheap_table FUTURES EVERY AT < boards     Costs of the measured first locks of `headroom_boards` in FUTURES dealt futures, for every EVERY-th board from AT on:
//! seed, lock, then for every first lock its costs in rows. SALT=n deals other futures.
use blockfish::decision::{Engine, Strategy};
use std::{io::BufRead, time::Instant};
fn main() {
    let a: Vec<u64> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.learn();
    let mut t = e.steady_table();
    let salt = 0x2545f4914f6cdd1d ^ std::env::var("SALT").map_or(0, |x| x.parse::<u64>().unwrap() << 40);
    let (mut n, start) = (0, Instant::now());
    for (_, l) in std::io::stdin().lock().lines().enumerate().filter(|x| x.0 as u64 % a[1] == a[2]) {
        let l = l.unwrap();
        let p: Vec<&str> = l.split('\t').collect();
        let list: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let c = t.costs(&serde_json::from_str(p[3]).unwrap(), &list, 0..a[0], salt);
        n += c.iter().map(|x| x.len()).sum::<usize>();
        let c: Vec<String> = c.iter().map(|x| x.iter().map(|v| format!("{v:.5}")).collect::<Vec<_>>().join(",")).collect();
        println!("{}\t{}\t{}", p[0], p[1], c.join("\t"))
    }
    eprintln!("{n} plays, {:.2} ms each", start.elapsed().as_secs_f64() * 1000. / n as f64)
}

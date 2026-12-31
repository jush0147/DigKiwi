//! cheap_table FUTURES EVERY AT [NET FORM] < boards     Costs of the measured first locks of `headroom_boards` in FUTURES dealt futures, for every EVERY-th board from AT on:
//! seed, lock, then for every first lock its costs in rows with the luck off. SALT=n deals other futures. BOTH=1: a colon and the cost with the luck left in follow.
//! NET is a small network or `-`, FORM locks:beam:beam:futures:ahead:last:luck:top:end:end:lite, by default 4:128:44:12:10:64:8:6:64:16:0.
use blockfish::decision::{Engine, SteadyForm, Strategy, USUAL};
use std::{io::BufRead, time::Instant};
fn main() {
    let b: Vec<String> = std::env::args().skip(1).collect();
    let a: Vec<u64> = b[..3].iter().map(|x| x.parse().unwrap()).collect();
    let lite = b.get(3).filter(|x| *x != "-").map(|x| std::fs::read(x).unwrap());
    let form = b.get(4).map_or(USUAL, |x| {
        let v: Vec<usize> = x.split(':').map(|x| x.parse().unwrap()).collect();
        SteadyForm { locks: v[0], beams: (v[1], v[2]), worlds: v[3], ahead: v[4], last: v[5], luck: v[6], top: v[7], end: (v[8], v[9]), lite: v[10] as u8 }
    });
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.learn();
    let mut t = e.steady_table(form, lite.as_deref());
    let salt = 0x2545f4914f6cdd1d ^ std::env::var("SALT").map_or(0, |x| x.parse::<u64>().unwrap() << 40);
    let both = std::env::var_os("BOTH").is_some();
    let (mut n, start) = (0, Instant::now());
    for (_, l) in std::io::stdin().lock().lines().enumerate().filter(|x| x.0 as u64 % a[1] == a[2]) {
        let l = l.unwrap();
        let p: Vec<&str> = l.split('\t').collect();
        let list: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let c = t.pairs(&serde_json::from_str(p[3]).unwrap(), &list, 0..a[0], salt);
        n += c.iter().map(|x| x.len()).sum::<usize>();
        let c: Vec<String> = c.iter().map(|x| x.iter().map(|v| if both { format!("{:.3}:{:.3}", v[0], v[1]) } else { format!("{:.5}", v[0]) }).collect::<Vec<_>>().join(",")).collect();
        println!("{}\t{}\t{}", p[0], p[1], c.join("\t"))
    }
    eprintln!("{n} plays, {:.2} ms each", start.elapsed().as_secs_f64() * 1000. / n as f64)
}

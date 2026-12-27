//! headroom_priced NET WORLDS EYE:BEAM:FAN:LOCKS:OTHER:CAP.. < lines of `headroom_boards`     Words about the measured first locks by plans that pay
//! for what they could not have known. One line a board: seed, lock, then for each setting `pEYE:BEAM@DEPTH=word,word,..` in rows for depths 0, 2, 4,
//! .. and `s..` the spread between futures of the gap to the first lock.
use blockfish::ai::exit::{limit::Priced, Net};
use std::io::BufRead;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (net, worlds) = (Net::open(&a[0]), a[1].parse::<usize>().unwrap());
    let mut set: Vec<Priced> = a[2..].iter().map(|x| {
        let v: Vec<f32> = x.split(':').map(|x| x.parse().unwrap()).collect();
        let n = |i: usize| v[i] as usize;
        Priced::new(n(0), n(1), n(2), n(3), n(4), v[5])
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
        for (x, name) in set.iter_mut().zip(&a[2..]) {
            let t0 = (std::time::Instant::now(), x.looks);
            let c = x.words(&net, &o, &tried, worlds, 0x2545f4914f6cdd1d);
            for d in (0..=x.locks).step_by(2) {
                line += &format!("\tp{name}@{d}={}", text(c.iter().map(|v| mean(&v.iter().map(|f| f[d]).collect::<Vec<_>>())).collect()));
                line += &format!("\ts{name}@{d}={}", text(c.iter().map(|v| {
                    let g: Vec<f64> = v.iter().zip(&c[0]).map(|(a, b)| a[d] - b[d]).collect();
                    let m = mean(&g);
                    mean(&g.iter().map(|x| (x - m).powi(2)).collect::<Vec<_>>()).sqrt()
                }).collect()))
            }
            eprintln!("{name}: {:.2} s, {} looks", t0.0.elapsed().as_secs_f64(), x.looks - t0.1)
        }
        println!("{line}")
    }
}

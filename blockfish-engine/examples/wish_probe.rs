//! wish_probe SAMPLES FUNNEL THREADS < lines of `lucky_boards`     What every measured first lock costs in every sampled future of the player's own
//! search, in thousandths of a row above the best of all, as `lucky_words` prints it: seed, lock, then a tab and the numbers for each lock.
//! With SAID=file, what the search itself says of each of them goes there: seed, lock, then the rows behind its best lock, which may be another one.
use blockfish::decision::{Engine, Observation, Strategy};
use std::{io::{BufRead, Write}, time::Instant};
fn main() {
    let a: Vec<usize> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(a[0], a[2]);
    e.learn();
    e.set_funnel(a[1] == 1);
    let mut file = std::env::var("SAID").ok().map(|x| std::fs::File::create(x).unwrap());
    let (mut spent, mut n, mut lost, mut all) = (0., 0, 0, 0);
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let p: Vec<&str> = line.split('\t').collect();
        let tried: Vec<(u64, u8, u8)> = p[2].split(';').filter(|x| !x.is_empty()).map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2].parse().unwrap())
        }).collect();
        if tried.len() < 2 {
            continue;
        }
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        let t = Instant::now();
        let (after, said, wishes) = e.wishes(&o);
        spent += t.elapsed().as_secs_f64();
        n += 1;
        let best = wishes.iter().flatten().min().unwrap();
        let text: Vec<String> = tried.iter().map(|x| {
            let i = after.iter().position(|y| y == x).expect("a lock the player does not have");
            wishes.iter().map(|w| {
                all += 1;
                lost += (w[i] - w.iter().min().unwrap() >= 1100) as usize;
                (w[i] - best).to_string()
            }).collect::<Vec<_>>().join(",")
        }).collect();
        if let Some(f) = &mut file {
            let top = said.iter().cloned().fold(f64::MAX, f64::min);
            let v: Vec<String> = tried.iter().map(|x| format!("{:.4}", (said[after.iter().position(|y| y == x).unwrap()] - top).min(99.))).collect();
            writeln!(f, "{}\t{}\t{}", p[0], p[1], v.join(",")).unwrap()
        }
        println!("{}\t{}\t{}", p[0], p[1], text.join("\t"))
    }
    eprintln!("{n} boards, {:.1} ms each, {:.1}% of the numbers unknown", 1000. * spent / n as f64, 100. * lost as f64 / all as f64)
}

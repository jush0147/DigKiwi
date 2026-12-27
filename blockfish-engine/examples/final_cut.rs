//! final_cut NET CUT.. < lines of `headroom_boards`     V2 Wide 48 Net's word about the measured first locks when only the best CUT last boards of every
//! future see the large network (Neon's #245; 64 in the shipped player). CUT may be W:T:END:CUT or W:T:END:CUT:WORLDS (twelve futures a unit, else 4), beams W wide before the reveal and from T to END after it (#246). One line a board: seed, lock, `fCUT=word,word,..` and `tCUT=milliseconds`.
use blockfish::ai::{exit::{limit::Words, Net}, kite::Knobs, Quick};
use std::{io::BufRead, sync::Arc, time::Instant};

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let quick = Quick::new(&a[0]).expect("not the shipped networks");
    let set: Vec<Knobs> = a[1..].iter().map(|x| {
        let v: Vec<usize> = x.split(':').map(|x| x.parse().unwrap()).collect();
        let (narrow, funnel) = if v.len() > 1 { ((v[0], v[1]), v[2]) } else { ((0, 0), 0) };
        Knobs { worlds: if v.len() > 4 { v[4] } else { 4 }, refine: v[if v.len() > 4 { 3 } else { v.len() - 1 }], narrow, funnel, ..Default::default() }
    }).collect();
    let mut w = Words::new(&Arc::new(Net::open(&a[0])), &set);
    w.hurry(&quick, &set);
    for l in std::io::stdin().lock().lines().map(|x| x.unwrap()) {
        let p: Vec<&str> = l.split('\t').collect();
        let tried: Vec<(u64, u8, bool)> = p[2].split(';').map(|x| {
            let v: Vec<&str> = x.split(',').collect();
            (v[0].parse().unwrap(), v[1].parse().unwrap(), v[2] == "1")
        }).collect();
        let o = serde_json::from_str(p[3]).unwrap();
        let mut line = format!("{}\t{}", p[0], p[1]);
        for (i, name) in a[1..].iter().enumerate() {
            let t0 = Instant::now();
            let v = w.ask(i, &o, &tried);
            let ms = 1000. * t0.elapsed().as_secs_f64();
            line += &format!("\tf{name}={}\tt{name}={ms:.2}", v.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(","))
        }
        println!("{line}")
    }
}

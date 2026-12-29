//! Evaluates mid-game horizon curve H in {6, 8, 9, 10(shipped), 12, 14} with net.bin
//! on the 2,422 choice boards of the frozen exam.
use blockfish::decision::{Engine, Observation, Strategy};
use std::{
    io::{self, BufRead, Write},
    time::Instant,
};

fn main() {
    let names: Vec<String> = std::env::args().skip(1).collect();
    assert!(!names.is_empty(), "usage: horizon_exam VARIANTS...");
    let mut players: Vec<Engine> = names
        .iter()
        .map(|n| {
            let mut e = Engine::new(Strategy::WideV2).expect("WideV2");
            e.sample(4, 4);
            e.learn();
            match n.as_str() {
                "h6" => e.set_horizon(Some(6)),
                "h8" => e.set_horizon(Some(8)),
                "h9" => e.set_horizon(Some(9)),
                "h11" => e.set_horizon(Some(11)),
                "h12" => e.set_horizon(Some(12)),
                "h8_fun" => {
                    e.set_horizon(Some(8));
                    e.set_linear_funnel(true);
                }
                "h12_fun" => {
                    e.set_horizon(Some(12));
                    e.set_linear_funnel(true);
                }
                "h14_fun" => {
                    e.set_horizon(Some(14));
                    e.set_linear_funnel(true);
                }
                _ => panic!("unknown variant: {}", n),
            }
            e
        })
        .collect();

    let stdin = io::stdin();
    let mut out = io::BufWriter::new(io::stdout());
    for line in stdin.lock().lines() {
        let l = line.unwrap();
        if l.is_empty() {
            continue;
        }
        let p: Vec<&str> = l.split('\t').collect();
        if !p[2].contains(';') {
            continue;
        }
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        write!(out, "{}\t{}\t{}\t{}\t{}", p[0], p[1], p[2], p[3], p[4]).unwrap();
        for (n, e) in names.iter().zip(&mut players) {
            let t = Instant::now();
            let d = e.decide(&o, None).unwrap();
            let ms = t.elapsed().as_secs_f64() * 1000.0;
            write!(out, "\t{n}={ms:.2} {}", serde_json::to_string(&d).unwrap()).unwrap();
        }
        writeln!(out).unwrap();
    }
    out.flush().unwrap();
}

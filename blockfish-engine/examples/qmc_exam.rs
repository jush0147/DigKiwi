//! Evaluates Latin-Hypercube Joint World Stratification (`strat_48`, `fun_lin_96`,
//! `fun_lin_96_strat`, `fun_lin_192`) on the 2,422 choice boards of the frozen exam.
use blockfish::decision::{Engine, Observation, Strategy};
use std::{
    io::{self, BufRead, Write},
    time::Instant,
};

fn main() {
    let names: Vec<String> = std::env::args().skip(1).collect();
    assert!(!names.is_empty(), "usage: qmc_exam VARIANTS...");
    let mut players: Vec<Engine> = names
        .iter()
        .map(|n| {
            let mut e = Engine::new(Strategy::WideV2).expect("WideV2");
            e.learn();
            match n.as_str() {
                "shipped" => {
                    e.sample(4, 4);
                }
                "strat_48" => {
                    e.sample(4, 4);
                    e.set_strat_worlds(true);
                }
                "fun_lin_48_strat" => {
                    e.sample(4, 4);
                    e.set_linear_funnel(true);
                    e.set_strat_worlds(true);
                }
                "fun_lin_96" => {
                    e.sample(8, 4);
                    e.set_linear_funnel(true);
                }
                "fun_lin_96_strat" => {
                    e.sample(8, 4);
                    e.set_linear_funnel(true);
                    e.set_strat_worlds(true);
                }
                "fun_lin_192" => {
                    e.sample(16, 4);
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
        // Skip single-lock boards (no choice) to save 25% compute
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

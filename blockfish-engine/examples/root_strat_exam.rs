//! Evaluates root-stratified FINAL selection (zero extra net.bin calls) on the
//! published 2,422-board frozen exam (strictly public Observation JSON).
use blockfish::decision::{Engine, Observation, Strategy};
use std::{
    io::{self, BufRead, Write},
    time::Instant,
};

fn main() {
    let names: Vec<String> = std::env::args().skip(1).collect();
    assert!(!names.is_empty(), "usage: root_strat_exam VARIANTS...");
    let mut players: Vec<Engine> = names
        .iter()
        .map(|n| {
            let mut e = Engine::new(Strategy::WideV2).expect("WideV2");
            e.sample(4, 4);
            e.learn();
            match n.as_str() {
                "shipped" => {}
                "shipped_s1" => e.set_strat_final_k(1),
                "shipped_s2" => e.set_strat_final_k(2),
                "fun_lin" => e.set_linear_funnel(true),
                "fun_lin_s1" => {
                    e.set_linear_funnel(true);
                    e.set_strat_final_k(1);
                }
                "fun_lin_s2" => {
                    e.set_linear_funnel(true);
                    e.set_strat_final_k(2);
                }
                _ => panic!("unknown variant: {n}"),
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
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        // Keep original shipped decision from p[4] for zero-cost baseline comparison!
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

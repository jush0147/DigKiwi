//! Evaluates frozen #284 players (`shipped`, `fun_base`, `sel_v2`) on the
//! published 2,422-board low-variance exam (strictly public Observation JSON).
use blockfish::decision::{Engine, Observation, Strategy};
use std::{
    io::{self, BufRead, Write},
    time::Instant,
};

fn main() {
    let names: Vec<String> = std::env::args().skip(1).collect();
    assert!(!names.is_empty(), "usage: selective_exam shipped fun_base sel_v2");
    let mut players: Vec<Engine> = names
        .iter()
        .map(|n| {
            let mut e = Engine::new(Strategy::WideV2).expect("WideV2");
            e.sample(4, 4);
            e.learn();
            match n.as_str() {
                "shipped" => {}
                "fun_base" => {
                    e.set_funnel(true);
                }
                "sel_v2" => {
                    e.set_funnel(true);
                    e.set_selective_v2(true);
                }
                "mc24_2step" => {
                    e.set_funnel(true);
                    e.set_sel_spec(blockfish::ai::kite::selective::MC24_2STEP_SPEC);
                }
                "mc16_3step" => {
                    e.set_funnel(true);
                    e.set_sel_spec(blockfish::ai::kite::selective::MC16_3STEP_SPEC);
                }
                "strong_2step" => {
                    e.set_funnel(true);
                    e.set_sel_spec(blockfish::ai::kite::selective::STRONG_2STEP_SPEC);
                }
                "fun_lin" => {
                    e.set_funnel_linear(true);
                }
                "sel_v2_lin" => {
                    e.set_funnel_linear(true);
                    e.set_selective_v2(true);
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
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        write!(out, "{}\t{}\t{}\t{}", p[0], p[1], p[2], p[3]).unwrap();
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

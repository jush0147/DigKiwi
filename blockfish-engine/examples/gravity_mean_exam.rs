//! Maps the gravity-bounded Mean-Pace Pareto frontier (plays = 24, 48, 72, 108, 150)
//! of `MeanPatient` (4-step 128/44 CV-rollouts, Top-6, 1D Bayesian KG) on frozen exam choice boards,
//! while checking exact legal Jstris gravity free-fall clearance (0.8s/row) on every board.
use blockfish::decision::{Engine, Observation, Strategy};
use std::{
    env,
    io::{self, BufRead, Write},
    time::Duration,
};

fn legal_fall_ms(obs: &Observation) -> f64 {
    let mut top_y = 0usize;
    for y in 0..20 {
        if (obs.rows[y] & 0x3ff) != 0 {
            top_y = y + 1;
        }
    }
    let drop_rows = 19usize.saturating_sub(top_y);
    drop_rows as f64 * 800.0
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let skip: usize = args.get(0).and_then(|s| s.parse().ok()).unwrap_or(0);
    let take: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(600);
    let checkpoints = [24usize, 48, 72, 108, 150];
    let names = ["mp24", "mp48", "mp72", "mp108", "mp150"];

    let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
    engine.sample(4, 4);
    engine.learn();
    // Initialize Patient's 4-thread Seat pool (target=156 loads FAR prior with mean-cost params)
    engine.patience(999, 156, 4, Duration::from_millis(3500));

    let stdin = io::stdin();
    let mut out = io::BufWriter::new(io::stdout());
    let mut seen = 0usize;
    let mut done = 0usize;
    let t0 = std::time::Instant::now();
    for line in stdin.lock().lines() {
        let l = line.unwrap();
        if l.is_empty() {
            continue;
        }
        let p: Vec<&str> = l.split('\t').collect();
        if !p[2].contains(';') {
            continue;
        }
        if seen < skip {
            seen += 1;
            continue;
        }
        seen += 1;
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        let fall_ms = legal_fall_ms(&o);
        // Strictly legal gravity-bounded per-board budget: leave >= 37.5% gravity margin + 400ms keys
        let legal_budget_ms = (fall_ms * 0.625 - 400.0).clamp(200.0, 3500.0);
        let curve = engine
            .decide_mean_curve(
                &o,
                &checkpoints,
                150,
                48,
                Duration::from_millis(legal_budget_ms as u64),
            )
            .unwrap();
        write!(out, "{}\t{}\t{}\t{}\t{}", p[0], p[1], p[2], p[3], p[4]).unwrap();
        for (name, (dec, ms)) in names.iter().zip(&curve) {
            write!(out, "\t{name}={ms:.2} {}", serde_json::to_string(dec).unwrap()).unwrap();
        }
        writeln!(out, "\tfall_ms={:.0}", fall_ms).unwrap();
        done += 1;
        if done % 100 == 0 || done == take {
            eprintln!(
                "Progress: {}/{} ({:.1}s, {:.2}s/board)",
                done,
                take,
                t0.elapsed().as_secs_f64(),
                t0.elapsed().as_secs_f64() / done as f64
            );
        }
        if done >= take {
            break;
        }
    }
    out.flush().unwrap();
}

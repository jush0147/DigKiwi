//! Maps gravity-bounded MeanPatient scaling axes (worlds, rollout depth, follower strength)
//! on the frozen exam choice boards with strict legal Jstris gravity clearance (0.8s/row).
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
    let mode = args.get(0).map(String::as_str).unwrap_or("l4_w96");
    let skip: usize = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let take: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(400);

    let (n_locks, narrow, f_times, most_worlds, max_plays, cap_ms, checkpoints, names): (
        usize,
        (usize, usize),
        usize,
        usize,
        usize,
        f64,
        Vec<usize>,
        Vec<&str>,
    ) = match mode {
        "l4_w96" => (
            4,
            (128, 44),
            1,
            96,
            240,
            4500.0,
            vec![108, 150, 192, 240],
            vec!["l4w96_108", "l4w96_150", "l4w96_192", "l4w96_240"],
        ),
        "l2_strong" => (
            2,
            (256, 88),
            2,
            96,
            240,
            3500.0,
            vec![72, 108, 150, 240],
            vec!["l2s_72", "l2s_108", "l2s_150", "l2s_240"],
        ),
        "l6_w48" => (
            6,
            (128, 44),
            1,
            48,
            150,
            4500.0,
            vec![72, 108, 150],
            vec!["l6_72", "l6_108", "l6_150"],
        ),
        other => panic!("unknown mode: {}", other),
    };

    let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
    engine.sample(4, 4);
    engine.learn();
    engine.patience_custom(
        999,
        156,
        4,
        Duration::from_millis(cap_ms as u64),
        narrow,
        f_times,
    );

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
        // Strictly legal gravity-bounded per-board budget: >= 30% gravity margin + 400ms keys
        let legal_budget_ms = (fall_ms * 0.70 - 400.0).clamp(200.0, cap_ms);
        let curve = engine
            .decide_mean_curve(
                &o,
                &checkpoints,
                max_plays,
                most_worlds,
                n_locks,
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
                "[{}] Progress: {}/{} ({:.1}s, {:.2}s/board)",
                mode,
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

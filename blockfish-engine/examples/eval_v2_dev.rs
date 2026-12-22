//! Multi-threaded closed-loop 100L dev benchmark for V2 Leaf Evaluator weights.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::v2_eval::V2_TOTAL_SIZE,
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    fs,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

#[derive(Clone)]
struct Arm {
    name: String,
    weights_path: Option<String>,
    scale_pct: i32,
    final_only: bool,
}

fn load_delta(path: &str) -> Box<[i16; V2_TOTAL_SIZE]> {
    let text = fs::read_to_string(path).unwrap_or_else(|e| panic!("read {}: {}", path, e));
    let mut arr = Box::new([0i16; V2_TOTAL_SIZE]);
    for (i, tok) in text.split_whitespace().enumerate() {
        if i < V2_TOTAL_SIZE {
            arr[i] = tok.parse().unwrap();
        }
    }
    arr
}

struct Res {
    seed: u64,
    arm: String,
    status: &'static str,
    pieces: u16,
    total_ms: f64,
    max_ms: f64,
}

fn play(seed: u64, arm: &Arm) -> Res {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = true;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = if let Some(ref path) = arm.weights_path {
        Engine::new_v2_eval(load_delta(path), arm.scale_pct, arm.final_only).expect("v2 engine")
    } else {
        Engine::new(Strategy::WideV2).expect("stock engine")
    };
    let mut remaining = 100u16;
    let mut locked = 0u16;
    let mut total_us = 0u64;
    let mut max_us = 0u64;

    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        if locked >= 320 {
            break "limit";
        }
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let obs = Observation {
            current: st.current_piece_type().unwrap(),
            next: st.next().try_into().unwrap(),
            hold: st.held(),
            garbage_rows: st.garbage_rows() as u16,
            remaining,
            locked,
            rows,
        };
        let t0 = Instant::now();
        let dec = engine.decide(&obs, None).expect("decide");
        let us = t0.elapsed().as_micros() as u64;
        total_us += us;
        if us > max_us {
            max_us = us;
        }
        match dec {
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                remaining -= st.hard_drop().1 as u16;
                locked += 1;
            }
            Decision::Stop { .. } => break "stop",
            Decision::NoMove => break "no_move",
        }
    };
    Res {
        seed,
        arm: arm.name.clone(),
        status,
        pieces: locked,
        total_ms: total_us as f64 / 1000.0,
        max_ms: max_us as f64 / 1000.0,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut start_seed = 1u64;
    let mut n_seeds = 32usize;
    let mut n_threads = 4usize;
    let mut selected: Vec<String> = vec![];
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--start-seed" => {
                i += 1;
                start_seed = args[i].parse().unwrap();
            }
            "--seeds" => {
                i += 1;
                n_seeds = args[i].parse().unwrap();
            }
            "--threads" => {
                i += 1;
                n_threads = args[i].parse().unwrap();
            }
            "--arms" => {
                i += 1;
                selected = args[i].split(',').map(|s| s.to_string()).collect();
            }
            _ => panic!("unknown arg: {}", args[i]),
        }
        i += 1;
    }

    let catalog = vec![
        Arm {
            name: "stock".into(),
            weights_path: None,
            scale_pct: 0,
            final_only: false,
        },
        Arm {
            name: "full_20".into(),
            weights_path: Some("/tmp/v2_eval_full.txt".into()),
            scale_pct: 20,
            final_only: false,
        },
        Arm {
            name: "full_35".into(),
            weights_path: Some("/tmp/v2_eval_full.txt".into()),
            scale_pct: 35,
            final_only: false,
        },
        Arm {
            name: "full_50".into(),
            weights_path: Some("/tmp/v2_eval_full.txt".into()),
            scale_pct: 50,
            final_only: false,
        },
        Arm {
            name: "full1000_50".into(),
            weights_path: Some("/tmp/v2_eval_full_1000.txt".into()),
            scale_pct: 50,
            final_only: false,
        },
        Arm {
            name: "extra_50".into(),
            weights_path: Some("/tmp/v2_eval_extra.txt".into()),
            scale_pct: 50,
            final_only: false,
        },
        Arm {
            name: "extra_100".into(),
            weights_path: Some("/tmp/v2_eval_extra.txt".into()),
            scale_pct: 100,
            final_only: false,
        },
    ];
    let arms: Vec<Arm> = if selected.is_empty() {
        catalog
    } else {
        selected
            .iter()
            .map(|name| {
                catalog
                    .iter()
                    .find(|a| &a.name == name)
                    .unwrap_or_else(|| panic!("unknown arm: {}", name))
                    .clone()
            })
            .collect()
    };

    let jobs: Vec<(u64, Arm)> = (start_seed..(start_seed + n_seeds as u64))
        .flat_map(|s| arms.iter().cloned().map(move |a| (s, a)))
        .collect();
    let jobs = Arc::new(jobs);
    let next_idx = Arc::new(AtomicUsize::new(0));
    let results = Arc::new(Mutex::new(Vec::<Res>::new()));
    let t0 = Instant::now();

    let mut handles = Vec::new();
    for _ in 0..n_threads {
        let jobs = Arc::clone(&jobs);
        let next_idx = Arc::clone(&next_idx);
        let results = Arc::clone(&results);
        handles.push(thread::spawn(move || loop {
            let idx = next_idx.fetch_add(1, Ordering::Relaxed);
            if idx >= jobs.len() {
                break;
            }
            let (seed, ref arm) = jobs[idx];
            let r = play(seed, arm);
            results.lock().unwrap().push(r);
        }));
    }
    for h in handles {
        h.join().unwrap();
    }

    let res = results.lock().unwrap();
    let mut by_arm: std::collections::BTreeMap<String, Vec<&Res>> = std::collections::BTreeMap::new();
    for r in res.iter() {
        by_arm.entry(r.arm.clone()).or_default().push(r);
    }
    for v in by_arm.values_mut() {
        v.sort_by_key(|r| r.seed);
    }
    let stock = &by_arm["stock"];

    println!(
        "V2 Leaf Eval Closed-Loop Dev: N={} seeds, wall={:.1}s",
        n_seeds,
        t0.elapsed().as_secs_f64()
    );
    println!(
        "{:<14} {:>4} {:>7} {:>18} {:>9} {:>7} {:>7}",
        "arm", "fin", "mean", "delta_vs_stock", "W/T/L", "ms/lk", "maxms"
    );
    for a in &arms {
        let v = &by_arm[&a.name];
        let fin = v.iter().filter(|r| r.status == "finish").count();
        let mean = v.iter().map(|r| r.pieces as f64).sum::<f64>() / v.len() as f64;
        let tot_ms: f64 = v.iter().map(|r| r.total_ms).sum();
        let tot_lk: usize = v.iter().map(|r| r.pieces as usize).sum();
        let max_ms = v.iter().map(|r| r.max_ms).fold(0.0f64, f64::max);
        let (delta_s, wtl_s) = if a.name == "stock" {
            ("0.000".to_string(), "-".to_string())
        } else {
            let diffs: Vec<f64> = v
                .iter()
                .zip(stock.iter())
                .map(|(x, y)| x.pieces as f64 - y.pieces as f64)
                .collect();
            let m = diffs.iter().sum::<f64>() / diffs.len() as f64;
            let var = diffs.iter().map(|d| (d - m).powi(2)).sum::<f64>()
                / (diffs.len() - 1).max(1) as f64;
            let se = (var / diffs.len() as f64).sqrt();
            let w = diffs.iter().filter(|&&d| d < 0.0).count();
            let t = diffs.iter().filter(|&&d| d == 0.0).count();
            let l = diffs.iter().filter(|&&d| d > 0.0).count();
            (
                format!("{:+.3} ± {:.3}", m, 1.96 * se),
                format!("{}/{}/{}", w, t, l),
            )
        };
        println!(
            "{:<14} {:>4} {:>7.3} {:>18} {:>9} {:>7.1} {:>7.1}",
            a.name,
            fin,
            mean,
            delta_s,
            wtl_s,
            tot_ms / tot_lk as f64,
            max_ms
        );
    }
}

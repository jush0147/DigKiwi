//! Dev benchmark for V2 Wide 48 (`main` 8c46bbb):
//! Tests Q14 i16 quantization, exact_depth_bag, GroupedD1, and narrow + V2Eval fusion.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::v3_eval::{load_v2_delta, NarrowWeights, V3Spec},
    decision::{Decision, Engine, Observation},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

#[derive(Clone)]
struct Arm {
    name: &'static str,
    spec: V3Spec,
}

struct Res {
    seed: u64,
    arm: &'static str,
    status: &'static str,
    pieces: u16,
    total_ms: f64,
    max_ms: f64,
}

fn play(seed: u64, arm: &Arm, times: usize, engine_threads: usize) -> Res {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = true;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = Engine::new_v3_eval(arm.spec.clone(), times, engine_threads).expect("engine");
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
        arm: arm.name,
        status,
        pieces: locked,
        total_ms: total_us as f64 / 1000.0,
        max_ms: max_us as f64 / 1000.0,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut start_seed = 1u64;
    let mut n_seeds = 16usize;
    let mut times = 4usize; // V2 Wide 48 (4 * 12)
    let mut workers = 4usize;
    let mut engine_threads = 1usize;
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
            "--times" => {
                i += 1;
                times = args[i].parse().unwrap();
            }
            "--workers" => {
                i += 1;
                workers = args[i].parse().unwrap();
            }
            "--engine-threads" => {
                i += 1;
                engine_threads = args[i].parse().unwrap();
            }
            "--arms" => {
                i += 1;
                selected = args[i].split(',').map(|s| s.to_string()).collect();
            }
            _ => panic!("unknown arg: {}", args[i]),
        }
        i += 1;
    }

    let narrow_f32 = Arc::new(NarrowWeights::load_f32("/tmp/opus_leaf/narrow.bin"));
    let narrow_q14 = Arc::new(NarrowWeights::load_q14("/tmp/opus_leaf/narrow.bin"));
    let v2_delta: Arc<[i16; 8192]> = Arc::from(load_v2_delta("/tmp/opus_leaf/v2_eval_full.txt"));

    let catalog = vec![
        Arm {
            name: "plain48",
            spec: V3Spec {
                narrow: None,
                narrow_scale_pct: 0,
                fade_rows: 10,
                exact_depth_bag: false,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: false,
                prune_margin: 0,
            },
        },
        Arm {
            name: "narrow_f32",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_f32)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: false,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: false,
                prune_margin: 0,
            },
        },
        Arm {
            name: "narrow_q14",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: false,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: false,
                prune_margin: 0,
            },
        },
        Arm {
            name: "narrow_bag",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: false,
                prune_margin: 0,
            },
        },
        Arm {
            name: "narrow_bag_grp",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: true,
                prune_margin: 0,
            },
        },
        Arm {
            name: "narrow_p2000",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: true,
                prune_margin: 2000,
            },
        },
        Arm {
            name: "narrow_p1500",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: true,
                prune_margin: 1500,
            },
        },
        Arm {
            name: "narrow_p1000",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: true,
                prune_margin: 1000,
            },
        },
        Arm {
            name: "fuse_15",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: Some(Arc::clone(&v2_delta)),
                v2_scale_pct: 15,
                grouped_d1: true,
                prune_margin: 0,
            },
        },
        Arm {
            name: "fuse_25",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: Some(Arc::clone(&v2_delta)),
                v2_scale_pct: 25,
                grouped_d1: true,
                prune_margin: 0,
            },
        },
        Arm {
            name: "fuse_35",
            spec: V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: Some(Arc::clone(&v2_delta)),
                v2_scale_pct: 35,
                grouped_d1: true,
                prune_margin: 0,
            },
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
                    .find(|a| a.name == name)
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
    for _ in 0..workers {
        let jobs = Arc::clone(&jobs);
        let next_idx = Arc::clone(&next_idx);
        let results = Arc::clone(&results);
        handles.push(thread::spawn(move || loop {
            let idx = next_idx.fetch_add(1, Ordering::Relaxed);
            if idx >= jobs.len() {
                break;
            }
            let (seed, ref arm) = jobs[idx];
            let r = play(seed, arm, times, engine_threads);
            results.lock().unwrap().push(r);
        }));
    }
    for h in handles {
        h.join().unwrap();
    }

    let res = results.lock().unwrap();
    let mut by_arm: std::collections::BTreeMap<&'static str, Vec<&Res>> =
        std::collections::BTreeMap::new();
    for r in res.iter() {
        by_arm.entry(r.arm).or_default().push(r);
    }
    for v in by_arm.values_mut() {
        v.sort_by_key(|r| r.seed);
    }
    let base_name = arms[0].name;
    let base = &by_arm[base_name];

    println!(
        "V3 Dev (times={}, workers={}, eng_thr={}): seeds {}..{} (N={}), wall={:.1}s",
        times,
        workers,
        engine_threads,
        start_seed,
        start_seed + n_seeds as u64 - 1,
        n_seeds,
        t0.elapsed().as_secs_f64()
    );
    println!(
        "{:<16} {:>4} {:>7} {:>18} {:>9} {:>7} {:>7}",
        "arm", "fin", "mean", format!("delta_vs_{}", base_name), "W/T/L", "ms/lk", "maxms"
    );
    for a in &arms {
        let v = &by_arm[a.name];
        let fin = v.iter().filter(|r| r.status == "finish").count();
        let mean = v.iter().map(|r| r.pieces as f64).sum::<f64>() / v.len() as f64;
        let tot_ms: f64 = v.iter().map(|r| r.total_ms).sum();
        let tot_lk: usize = v.iter().map(|r| r.pieces as usize).sum();
        let max_ms = v.iter().map(|r| r.max_ms).fold(0.0f64, f64::max);
        let (ds, wtl) = if a.name == base_name {
            ("0.000".to_string(), "-".to_string())
        } else {
            let diffs: Vec<f64> = v
                .iter()
                .zip(base.iter())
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
            "{:<16} {:>4} {:>7.3} {:>18} {:>9} {:>7.1} {:>7.1}",
            a.name,
            fin,
            mean,
            ds,
            wtl,
            tot_ms / tot_lk as f64,
            max_ms
        );
    }
}

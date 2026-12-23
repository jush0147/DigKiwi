//! Frozen 4-thread real-time paired blind evaluator for V2 Wide 48 + narrow:
//! Control:  narrow_f32     (exact Opus #109 f32 narrow on main 8c46bbb spread())
//! Ablation: narrow_bag_grp (Q14 i16 + exact_depth_bag + parallel GroupedD1)
//! Full:     narrow_p1000   (narrow_bag_grp + pre-narrow bound pruning M=1000)
//! Runs 3 arms in Latin-square rotated order (idx % 3) with 4 engine threads per game.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::v3_eval::{NarrowWeights, V3Spec},
    decision::{Decision, Engine, Observation},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    fs::{self, File},
    io::{BufWriter, Write},
    sync::Arc,
    time::Instant,
};

struct Row {
    seed: u64,
    arm: &'static str,
    status: &'static str,
    pieces: u16,
    total_ms: f64,
    p99_ms: f64,
    max_ms: f64,
    over_250: usize,
}

fn play_one(seed: u64, arm_name: &'static str, spec: V3Spec, engine_threads: usize) -> Row {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = true;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = Engine::new_v3_eval(spec, 4, engine_threads).expect("engine");
    let mut remaining = 100u16;
    let mut locked = 0u16;
    let mut lock_us = Vec::with_capacity(220);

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
        lock_us.push(us);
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
    let total_us: u64 = lock_us.iter().sum();
    let over_250 = lock_us.iter().filter(|&&u| u > 250_000).count();
    lock_us.sort_unstable();
    let max_ms = lock_us.last().copied().unwrap_or(0) as f64 / 1000.0;
    let p99_ms = if lock_us.is_empty() {
        0.0
    } else {
        lock_us[(lock_us.len() * 99) / 100] as f64 / 1000.0
    };
    Row {
        seed,
        arm: arm_name,
        status,
        pieces: locked,
        total_ms: total_us as f64 / 1000.0,
        p99_ms,
        max_ms,
        over_250,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut seeds_file = String::new();
    let mut narrow_path = "/tmp/opus_leaf/narrow.bin".to_string();
    let mut start = 0usize;
    let mut count = usize::MAX;
    let mut engine_threads = 4usize;
    let mut out_csv = String::new();
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seeds-file" => {
                i += 1;
                seeds_file = args[i].clone();
            }
            "--narrow" => {
                i += 1;
                narrow_path = args[i].clone();
            }
            "--start" => {
                i += 1;
                start = args[i].parse().unwrap();
            }
            "--count" => {
                i += 1;
                count = args[i].parse().unwrap();
            }
            "--engine-threads" => {
                i += 1;
                engine_threads = args[i].parse().unwrap();
            }
            "--out" => {
                i += 1;
                out_csv = args[i].clone();
            }
            _ => panic!("unknown arg: {}", args[i]),
        }
        i += 1;
    }

    let narrow_f32 = Arc::new(NarrowWeights::load_f32(&narrow_path));
    let narrow_q14 = Arc::new(NarrowWeights::load_q14(&narrow_path));

    let arms: [(&'static str, V3Spec); 3] = [
        (
            "narrow_f32",
            V3Spec {
                narrow: Some(Arc::clone(&narrow_f32)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: false,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: false,
                prune_margin: 0,
            },
        ),
        (
            "narrow_bag_grp",
            V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: true,
                prune_margin: 0,
            },
        ),
        (
            "narrow_p1000",
            V3Spec {
                narrow: Some(Arc::clone(&narrow_q14)),
                narrow_scale_pct: 100,
                fade_rows: 10,
                exact_depth_bag: true,
                v2_delta: None,
                v2_scale_pct: 0,
                grouped_d1: true,
                prune_margin: 1000,
            },
        ),
    ];

    let all_seeds: Vec<u64> = fs::read_to_string(&seeds_file)
        .expect("read seeds")
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.trim().parse::<u64>().unwrap())
        .collect();
    let end = (start + count).min(all_seeds.len());
    let slice = &all_seeds[start..end];

    let mut out_rows = Vec::with_capacity(slice.len() * 3);
    let t0 = Instant::now();
    for (local_i, &seed) in slice.iter().enumerate() {
        let rot = (start + local_i) % 3;
        for step in 0..3 {
            let a_idx = (rot + step) % 3;
            let (name, ref spec) = arms[a_idx];
            out_rows.push(play_one(seed, name, spec.clone(), engine_threads));
        }
    }
    out_rows.sort_by_key(|r| (r.seed, r.arm));

    if !out_csv.is_empty() {
        let mut f = BufWriter::new(File::create(&out_csv).expect("create csv"));
        writeln!(
            f,
            "seed,arm,status,pieces,total_ms,mean_lock_ms,p99_ms,max_ms,over_250"
        )
        .unwrap();
        for r in &out_rows {
            writeln!(
                f,
                "{},{},{},{},{:.3},{:.3},{:.3},{:.3},{}",
                r.seed,
                r.arm,
                r.status,
                r.pieces,
                r.total_ms,
                r.total_ms / r.pieces.max(1) as f64,
                r.p99_ms,
                r.max_ms,
                r.over_250
            )
            .unwrap();
        }
        f.flush().unwrap();
    }

    println!(
        "Shard [{}..{}) N={}, eng_thr={}, wall={:.1}s",
        start,
        end,
        slice.len(),
        engine_threads,
        t0.elapsed().as_secs_f64()
    );
    for (name, _) in &arms {
        let v: Vec<&Row> = out_rows.iter().filter(|r| r.arm == *name).collect();
        let mean_pcs = v.iter().map(|r| r.pieces as f64).sum::<f64>() / v.len() as f64;
        let tot_ms: f64 = v.iter().map(|r| r.total_ms).sum();
        let tot_lk: usize = v.iter().map(|r| r.pieces as usize).sum();
        let max_ms = v.iter().map(|r| r.max_ms).fold(0.0f64, f64::max);
        let o250: usize = v.iter().map(|r| r.over_250).sum();
        println!(
            "  {:<15} mean_pcs={:.3}  ms/lk={:.2}  max_ms={:.1}  >250={}",
            name,
            mean_pcs,
            tot_ms / tot_lk as f64,
            max_ms,
            o250
        );
    }
}

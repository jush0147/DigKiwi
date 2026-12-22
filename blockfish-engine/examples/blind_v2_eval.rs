//! Frozen paired blind evaluator: stock `wide_v2` vs `V2Eval-35` (rem > 12).
//! Strict Next-5, pure CPU, Latin-square rotated arm order per seed.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::v2_eval::V2_TOTAL_SIZE,
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    fs::{self, File},
    io::{BufWriter, Write},
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

fn load_delta(path: &str) -> Box<[i16; V2_TOTAL_SIZE]> {
    let text = fs::read_to_string(path).unwrap_or_else(|e| panic!("read {}: {}", path, e));
    let mut arr = Box::new([0i16; V2_TOTAL_SIZE]);
    let mut n = 0;
    for tok in text.split_whitespace() {
        assert!(n < V2_TOTAL_SIZE, "too many weights");
        arr[n] = tok.parse().unwrap();
        n += 1;
    }
    assert_eq!(n, V2_TOTAL_SIZE, "expected {} weights", V2_TOTAL_SIZE);
    arr
}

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

fn play_one(seed: u64, is_v2: bool, delta: &[i16; V2_TOTAL_SIZE]) -> Row {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = true;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = if is_v2 {
        Engine::new_v2_eval(Box::new(*delta), 35, false).expect("v2 engine")
    } else {
        Engine::new(Strategy::WideV2).expect("stock engine")
    };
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
        arm: if is_v2 { "v2eval_35" } else { "stock" },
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
    let mut weights_file = "../research/v2_leaf_eval/v2_eval_full.txt".to_string();
    let mut start = 0usize;
    let mut count = usize::MAX;
    let mut threads = 4usize;
    let mut out_csv = String::new();
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seeds-file" => {
                i += 1;
                seeds_file = args[i].clone();
            }
            "--weights" => {
                i += 1;
                weights_file = args[i].clone();
            }
            "--start" => {
                i += 1;
                start = args[i].parse().unwrap();
            }
            "--count" => {
                i += 1;
                count = args[i].parse().unwrap();
            }
            "--threads" => {
                i += 1;
                threads = args[i].parse().unwrap();
            }
            "--out" => {
                i += 1;
                out_csv = args[i].clone();
            }
            _ => panic!("unknown arg: {}", args[i]),
        }
        i += 1;
    }

    let delta = Arc::new(load_delta(&weights_file));
    let all_seeds: Vec<u64> = fs::read_to_string(&seeds_file)
        .expect("read seeds file")
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.trim().parse::<u64>().unwrap())
        .collect();
    let end = (start + count).min(all_seeds.len());
    let slice = all_seeds[start..end].to_vec();

    // Paired execution with Latin-square rotation per seed (idx % 2).
    let jobs = Arc::new(slice);
    let next_idx = Arc::new(AtomicUsize::new(0));
    let rows = Arc::new(Mutex::new(Vec::<Row>::with_capacity(jobs.len() * 2)));
    let t0 = Instant::now();

    let mut handles = Vec::new();
    for _ in 0..threads {
        let jobs = Arc::clone(&jobs);
        let next_idx = Arc::clone(&next_idx);
        let rows = Arc::clone(&rows);
        let delta = Arc::clone(&delta);
        handles.push(thread::spawn(move || loop {
            let idx = next_idx.fetch_add(1, Ordering::Relaxed);
            if idx >= jobs.len() {
                break;
            }
            let seed = jobs[idx];
            let (first_v2, second_v2) = if idx % 2 == 0 {
                (false, true)
            } else {
                (true, false)
            };
            let r1 = play_one(seed, first_v2, &delta);
            let r2 = play_one(seed, second_v2, &delta);
            let mut guard = rows.lock().unwrap();
            guard.push(r1);
            guard.push(r2);
        }));
    }
    for h in handles {
        h.join().unwrap();
    }

    let mut out_rows = rows.lock().unwrap();
    out_rows.sort_by_key(|r| (r.seed, r.arm));

    if !out_csv.is_empty() {
        let mut f = BufWriter::new(File::create(&out_csv).expect("create out_csv"));
        writeln!(
            f,
            "seed,arm,status,pieces,total_ms,mean_lock_ms,p99_ms,max_ms,over_250"
        )
        .unwrap();
        for r in out_rows.iter() {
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

    let stock: Vec<&Row> = out_rows.iter().filter(|r| r.arm == "stock").collect();
    let v2: Vec<&Row> = out_rows.iter().filter(|r| r.arm == "v2eval_35").collect();
    let s_mean = stock.iter().map(|r| r.pieces as f64).sum::<f64>() / stock.len() as f64;
    let v_mean = v2.iter().map(|r| r.pieces as f64).sum::<f64>() / v2.len() as f64;
    let diffs: Vec<f64> = v2
        .iter()
        .zip(stock.iter())
        .map(|(a, b)| a.pieces as f64 - b.pieces as f64)
        .collect();
    let d_mean = diffs.iter().sum::<f64>() / diffs.len() as f64;
    let d_var = diffs.iter().map(|d| (d - d_mean).powi(2)).sum::<f64>()
        / (diffs.len() - 1).max(1) as f64;
    let d_se = (d_var / diffs.len() as f64).sqrt();
    let wins = diffs.iter().filter(|&&d| d < 0.0).count();
    let ties = diffs.iter().filter(|&&d| d == 0.0).count();
    let losses = diffs.iter().filter(|&&d| d > 0.0).count();
    let s_ms = stock.iter().map(|r| r.total_ms).sum::<f64>()
        / stock.iter().map(|r| r.pieces as usize).sum::<usize>() as f64;
    let v_ms = v2.iter().map(|r| r.total_ms).sum::<f64>()
        / v2.iter().map(|r| r.pieces as usize).sum::<usize>() as f64;
    let s_max = stock.iter().map(|r| r.max_ms).fold(0.0f64, f64::max);
    let v_max = v2.iter().map(|r| r.max_ms).fold(0.0f64, f64::max);
    let v_o250: usize = v2.iter().map(|r| r.over_250).sum();
    println!(
        "Shard [{}..{}) N={}, wall={:.1}s | stock={:.3} ({:.1} ms/lk, max {:.1}) | v2eval_35={:.3} ({:.1} ms/lk, max {:.1}, >250={}) | delta={:+.3} ± {:.3} (W/T/L={}/{}/{})",
        start,
        end,
        stock.len(),
        t0.elapsed().as_secs_f64(),
        s_mean,
        s_ms,
        s_max,
        v_mean,
        v_ms,
        v_max,
        v_o250,
        d_mean,
        1.96 * d_se,
        wins,
        ties,
        losses
    );
}

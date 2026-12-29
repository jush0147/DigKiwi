//! Multi-worker real 100L trajectory logger for Optimal Stopping (Soft-Bound) research.
//! Uses exact shipped `Engine::new(Strategy::WideV2)` + `sample(4, 1)` + `learn()`.
//! Logs per-lock visible state `(lock, dug, world_cost_milli, cap_cells, cap_height)` and
//! exact deterministic `Bound { target }.should_stop(&obs)` first-stop locks for
//! T in {175, 172, 165, 161, 156}.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Bound, Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    env,
    fs::{self, File},
    io::{BufRead, BufReader, BufWriter, Write},
    rc::Rc,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

const TARGETS: [u16; 5] = [175, 172, 165, 161, 156];

fn observe(st: &Stacker, dug: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation {
        current: st.current_piece_type().unwrap(),
        next: st.next().try_into().unwrap(),
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining: 100 - dug,
        locked,
        rows,
    }
}

fn cap_stats(obs: &Observation) -> (u16, u16) {
    let g = obs.garbage_rows as usize;
    let mut cells = 0u16;
    let mut height = 0u16;
    for y in g..20 {
        let bits = obs.rows[y] & 0x3ff;
        if bits != 0 {
            cells += bits.count_ones() as u16;
            height = (y - g + 1) as u16;
        }
    }
    (cells, height)
}

fn run_one_game(engine: &mut Engine, seed: u64, log_trace: bool) -> (u16, bool, [u16; 5], Vec<String>) {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(seed)));
    let (mut dug, mut locks) = (0u16, 0u16);
    let mut det_stop = [0u16; 5]; // 0 = never stopped before finish
    let mut trace_lines = if log_trace { Vec::with_capacity(200) } else { Vec::new() };
    let mut topout = false;

    while dug < 100 {
        if locks >= 600 {
            topout = true;
            break;
        }
        let obs = observe(&st, dug, locks);
        for (idx, &t) in TARGETS.iter().enumerate() {
            if det_stop[idx] == 0 {
                if let Ok(true) = (Bound { target: t }).should_stop(&obs) {
                    det_stop[idx] = locks;
                }
            }
        }
        let dec = engine.decide(&obs, None);
        let Ok(Decision::Play { mut inputs, .. }) = dec else {
            topout = true;
            break;
        };
        let wcost = engine.last_world_cost_milli();
        if log_trace {
            let (cells, height) = cap_stats(&obs);
            let wcost_str = match wcost {
                Some(v) => format!("{:.1}", v),
                None => "nan".to_string(),
            };
            trace_lines.push(format!(
                "{},{},{},{},{},{}",
                seed, locks, dug, wcost_str, cells, height
            ));
        }
        if inputs.pop() != Some(Input::HD) {
            topout = true;
            break;
        }
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug >= 100 {
            break;
        }
        if st.is_top_out() {
            topout = true;
            break;
        }
    }
    (locks, topout, det_stop, trace_lines)
}

fn verify_shipped_parity() {
    let t0 = Instant::now();
    let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
    engine.sample(4, 1);
    engine.learn();
    let (locks, topout, det_stop, _) = run_one_game(&mut engine, 7846402816084111374, false);
    assert!(!topout, "shipped parity topout!");
    assert_eq!(
        locks, 184,
        "shipped parity mismatch: expected 184, got {}",
        locks
    );
    eprintln!(
        "[VERIFY OK] shipped(7846402816084111374) == {} (0 topouts, {:.2}s, det_stop={:?})",
        locks,
        t0.elapsed().as_secs_f64(),
        det_stop
    );
}

fn load_seeds(path: &str) -> Vec<u64> {
    let f = File::open(path).expect("open seeds file");
    let mut seeds = Vec::new();
    for line in BufReader::new(f).lines() {
        let s = line.expect("read line");
        let s = s.trim();
        if s.is_empty() || s.starts_with('#') || s.starts_with("seed") {
            continue;
        }
        let tok = s.split(',').next().unwrap().trim();
        seeds.push(tok.parse::<u64>().expect("parse u64 seed"));
    }
    seeds
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut verify = false;
    let mut seeds_file: Option<String> = None;
    let mut out_summary: Option<String> = None;
    let mut out_trace: Option<String> = None;
    let mut workers: usize = 4;
    let mut max_games: Option<usize> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--verify" => verify = true,
            "--seeds" => {
                i += 1;
                seeds_file = Some(args[i].clone());
            }
            "--summary" => {
                i += 1;
                out_summary = Some(args[i].clone());
            }
            "--trace" => {
                i += 1;
                out_trace = Some(args[i].clone());
            }
            "--workers" => {
                i += 1;
                workers = args[i].parse().expect("workers");
            }
            "--limit" => {
                i += 1;
                max_games = Some(args[i].parse().expect("limit"));
            }
            other => panic!("unknown arg: {}", other),
        }
        i += 1;
    }

    if verify {
        verify_shipped_parity();
    }

    let Some(sf) = seeds_file else {
        if !verify {
            eprintln!("Usage: trace_100l [--verify] --seeds FILE --summary CSV [--trace CSV] [--workers N] [--limit N]");
        }
        return;
    };

    let mut seeds = load_seeds(&sf);
    if let Some(lim) = max_games {
        seeds.truncate(lim);
    }
    let total = seeds.len();
    eprintln!("Running {} games on {} workers...", total, workers);

    if let Some(ref p) = out_summary {
        if let Some(parent) = std::path::Path::new(p).parent() {
            let _ = fs::create_dir_all(parent);
        }
    }
    if let Some(ref p) = out_trace {
        if let Some(parent) = std::path::Path::new(p).parent() {
            let _ = fs::create_dir_all(parent);
        }
    }

    let sum_writer = out_summary.map(|p| {
        let mut w = BufWriter::new(File::create(p).expect("create summary"));
        writeln!(w, "seed,locks,topout,det175,det172,det165,det161,det156").unwrap();
        Arc::new(Mutex::new(w))
    });
    let trace_writer = out_trace.map(|p| {
        let mut w = BufWriter::new(File::create(p).expect("create trace"));
        writeln!(w, "seed,lock,dug,world_cost_milli,cap_cells,cap_height").unwrap();
        Arc::new(Mutex::new(w))
    });

    let seeds = Arc::new(seeds);
    let next_idx = Arc::new(AtomicUsize::new(0));
    let done = Arc::new(AtomicUsize::new(0));
    let t0 = Instant::now();

    let mut handles = Vec::new();
    for _ in 0..workers {
        let seeds = Arc::clone(&seeds);
        let next_idx = Arc::clone(&next_idx);
        let done = Arc::clone(&done);
        let sum_w = sum_writer.clone();
        let tr_w = trace_writer.clone();
        let want_trace = tr_w.is_some();
        handles.push(thread::spawn(move || {
            let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
            engine.sample(4, 1);
            engine.learn();
            loop {
                let idx = next_idx.fetch_add(1, Ordering::Relaxed);
                if idx >= seeds.len() {
                    break;
                }
                let seed = seeds[idx];
                let (locks, topout, det, lines) = run_one_game(&mut engine, seed, want_trace);
                if let Some(ref sw) = sum_w {
                    let mut w = sw.lock().unwrap();
                    writeln!(
                        w,
                        "{},{},{},{},{},{},{},{}",
                        seed, locks, topout as u8, det[0], det[1], det[2], det[3], det[4]
                    )
                    .unwrap();
                }
                if let Some(ref tw) = tr_w {
                    let mut w = tw.lock().unwrap();
                    for l in &lines {
                        writeln!(w, "{}", l).unwrap();
                    }
                }
                let d = done.fetch_add(1, Ordering::Relaxed) + 1;
                if d % 16 == 0 || d == seeds.len() {
                    let el = t0.elapsed().as_secs_f64();
                    eprintln!(
                        "Progress: {}/{} ({:.1}s, {:.2}s/game)",
                        d,
                        seeds.len(),
                        el,
                        el / d as f64
                    );
                }
            }
        }));
    }

    for h in handles {
        h.join().unwrap();
    }
    if let Some(sw) = sum_writer {
        sw.lock().unwrap().flush().unwrap();
    }
    if let Some(tw) = trace_writer {
        tw.lock().unwrap().flush().unwrap();
    }
    eprintln!(
        "Done {} games in {:.2}s ({:.2}s/game)",
        total,
        t0.elapsed().as_secs_f64(),
        t0.elapsed().as_secs_f64() / total.max(1) as f64
    );
}

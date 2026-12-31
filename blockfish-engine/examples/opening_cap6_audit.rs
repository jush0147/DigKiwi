//! Opening (locks 1..=11) Unbiased Split-Half CRN Audit & `cap > 6` Real-Player Ceiling Audit.
//! Usage:
//!   opening_cap6_audit --verify
//!   opening_cap6_audit --opening <seeds_file> <out_jsonl> [start=0] [count=64]
//!   opening_cap6_audit --cap6-full <seeds_file> [count=16]
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::kite::selective::RolloutSpec,
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    env, fs,
    io::{BufWriter, Write},
    rc::Rc,
    time::Instant,
};

fn make_obs(st: &Stacker, total_lines: u16, dug: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((y, x), _) in st.matrix() {
        let yi = y as usize;
        if yi < 20 {
            rows[yi] |= 1u16 << (x as u16);
        }
    }
    let snap = st.snapshot().expect("snapshot");
    Observation {
        rows,
        current: snap.queue[0].as_char(),
        hold: snap.hold.map(|c| c.as_char()),
        next: [
            snap.queue[1].as_char(),
            snap.queue[2].as_char(),
            snap.queue[3].as_char(),
            snap.queue[4].as_char(),
            snap.queue[5].as_char(),
        ],
        garbage_rows: st.garbage_rows() as u16,
        remaining: total_lines - dug,
        locked,
    }
}

fn cap_height(obs: &Observation) -> usize {
    let g = obs.garbage_rows as usize;
    let mut h = 0usize;
    for y in g..20 {
        if obs.rows[y] != 0 {
            h = y - g + 1;
        }
    }
    h
}

fn apply_inputs(st: &mut Stacker, inputs: &[Input]) -> (usize, usize) {
    for &inp in inputs {
        match inp {
            Input::Left => { st.move_horizontal(-1); }
            Input::Right => { st.move_horizontal(1); }
            Input::CW => { st.rotate(1); }
            Input::CCW => { st.rotate(-1); }
            Input::Rot180 => { st.rotate(2); }
            Input::SD => { st.sonic_drop(); }
            Input::Hold => { st.hold(); }
            Input::HD => { return st.hard_drop(); }
        }
    }
    (0, 0)
}

fn run_verify() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut eng = Engine::new(Strategy::WideV2).expect("engine");
    eng.sample(4, 1);
    eng.learn();
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(7846402816084111374)));
    let mut dug = 0u16;
    let mut locks = 0u16;
    while dug < 100 && !st.is_top_out() {
        let obs = make_obs(&st, 100, dug, locks);
        match eng.decide(&obs, None).expect("decide") {
            Decision::Play { inputs, .. } => {
                let (_, ds) = apply_inputs(&mut st, &inputs);
                dug += ds as u16;
                locks += 1;
            }
            _ => panic!("unexpected non-play"),
        }
    }
    println!(
        "VERIFY shipped(7846402816084111374) = {} locks, dug={}, top_out={}",
        locks, dug, st.is_top_out()
    );
    assert_eq!(locks, 184, "shipped parity check failed");
    assert_eq!(dug, 100);
    assert!(!st.is_top_out());
}

const SPEC_A: RolloutSpec = RolloutSpec {
    steps: 4,
    worlds: 24,
    inner_w: 96,
    inner_worlds: 8,
    inner_width: 48,
    inner_h: 8,
    inner_final: 12,
    settle_w: 192,
    settle_worlds: 16,
    settle_width: 96,
    settle_h: 10,
    settle_final: 24,
    seed_salt: 0x1111_2222_3333_4444,
};

const SPEC_B: RolloutSpec = RolloutSpec {
    seed_salt: 0x9999_AAAA_BBBB_CCCC,
    ..SPEC_A
};

fn read_seeds(path: &str) -> Vec<u64> {
    fs::read_to_string(path)
        .expect("read seeds")
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.trim().parse::<u64>().expect("parse u64"))
        .collect()
}

fn run_cap6_full(seeds_path: &str, count: usize) {
    let seeds = read_seeds(seeds_path);
    let n = count.min(seeds.len());
    let rules = Rc::new(Ruleset::jstris_180());
    let mut eng = Engine::new(Strategy::WideV2).expect("WideV2");
    eng.sample(4, 4);
    eng.learn();

    let mut hist = [0usize; 8]; // 0..6, 7 = >=7
    let mut total_locks = 0usize;
    let mut hold_none_locks = 0usize;
    let mut topouts = 0usize;
    let t0 = Instant::now();

    for (gi, &seed) in seeds[..n].iter().enumerate() {
        let mut st = Stacker::new(Rc::clone(&rules), Config::jstris_100l(Some(seed)));
        let mut dug = 0u16;
        let mut locked = 0u16;
        while dug < 100 && !st.is_top_out() {
            let obs = make_obs(&st, 100, dug, locked);
            let h = cap_height(&obs).min(7);
            hist[h] += 1;
            total_locks += 1;
            if obs.hold.is_none() {
                hold_none_locks += 1;
            }
            match eng.decide(&obs, None).expect("decide") {
                Decision::Play { inputs, .. } => {
                    let (_, ds) = apply_inputs(&mut st, &inputs);
                    dug += ds as u16;
                    locked += 1;
                }
                _ => break,
            }
        }
        if st.is_top_out() { topouts += 1; }
        eprintln!("[cap6-full {}/{}] seed={} locks={} ({:.1}s)", gi + 1, n, seed, locked, t0.elapsed().as_secs_f64());
    }
    let (row5_l, tot_l) = eng.row5_stats();
    println!("CAP6_FULL games={} total_locks={} topouts={} hold_none_locks={} ({:.2}%)",
        n, total_locks, topouts, hold_none_locks, 100.0 * hold_none_locks as f64 / total_locks as f64);
    println!("ROOT_CAP_HEIGHT_HIST 0..=6,7+: {:?}", hist);
    println!("ROOT_GE5={} ({:.3}%), ROOT_GE6={} ({:.3}%), ROOT_GT6={} ({:.4}%)",
        hist[5] + hist[6] + hist[7], 100.0 * (hist[5] + hist[6] + hist[7]) as f64 / total_locks as f64,
        hist[6] + hist[7], 100.0 * (hist[6] + hist[7]) as f64 / total_locks as f64,
        hist[7], 100.0 * hist[7] as f64 / total_locks as f64);
    println!("PREFIX_LEAF_ROW5_OCC {}/{} ({:.4}%)",
        row5_l, tot_l, 100.0 * row5_l as f64 / tot_l.max(1) as f64);
}

fn run_opening(seeds_path: &str, out_path: &str, start: usize, count: usize) {
    let seeds = read_seeds(seeds_path);
    let end = (start + count).min(seeds.len());
    let rules = Rc::new(Ruleset::jstris_180());
    let mut eng = Engine::new(Strategy::WideV2).expect("WideV2");
    eng.sample(4, 4);
    eng.learn();

    let file = fs::File::create(out_path).expect("create out_jsonl");
    let mut out = BufWriter::new(file);
    let t_all = Instant::now();

    for (bi, &seed) in seeds[start..end].iter().enumerate() {
        let mut st = Stacker::new(Rc::clone(&rules), Config::jstris_100l(Some(seed)));
        let target_lock = (1 + (seed % 11)) as u16; // 1..=11
        let mut dug = 0u16;
        let mut locked = 0u16;
        let mut open_locks = 0usize;
        let mut open_hold_none = 0usize;
        let mut open_choice = 0usize;
        let mut found = false;

        while dug < 100 && !st.is_top_out() && locked < 20 {
            let obs = make_obs(&st, 100, dug, locked);
            let dec = eng.decide(&obs, None).expect("decide");
            let topk: Vec<((u64, u8, u8), f64)> = eng.last_topk().to_vec();
            let top2 = eng.last_top2();
            if locked < 12 {
                open_locks += 1;
                if obs.hold.is_none() {
                    open_hold_none += 1;
                }
                if topk.len() >= 2 {
                    open_choice += 1;
                }
            }
            if !found && locked >= target_lock && obs.hold.is_some() && topk.len() >= 2 {
                if let Some(ctx) = top2 {
                    let cands: Vec<(u64, u8, u8)> = topk.iter().map(|x| x.0).collect();
                    let gaps: Vec<f64> = topk.iter().map(|x| x.1).collect();
                    let t0 = Instant::now();
                    let (costs_a, ov_a) = eng.eval_topk_crn(&ctx, &cands, &SPEC_A).expect("A");
                    let (costs_b, ov_b) = eng.eval_topk_crn(&ctx, &cands, &SPEC_B).expect("B");
                    let ms = t0.elapsed().as_secs_f64() * 1000.0;
                    let rec = serde_json::json!({
                        "seed": seed,
                        "locked": locked,
                        "rem": obs.remaining,
                        "g": obs.garbage_rows,
                        "cap_h": cap_height(&obs),
                        "open_locks": open_locks,
                        "open_hold_none": open_hold_none,
                        "open_choice": open_choice,
                        "k": cands.len(),
                        "wide_gaps_milli": gaps,
                        "costs_a": costs_a,
                        "costs_b": costs_b,
                        "ov_a": ov_a,
                        "ov_b": ov_b,
                        "eval_ms": ms,
                    });
                    writeln!(out, "{}", rec).unwrap();
                    out.flush().unwrap();
                    eprintln!(
                        "[open {}/{}] seed={} L={} rem={} K={} ov={}+{} eval={:.1}s (tot {:.1}s)",
                        bi + 1, end - start, seed, locked, obs.remaining, cands.len(),
                        ov_a, ov_b, ms / 1000.0, t_all.elapsed().as_secs_f64()
                    );
                    found = true;
                    break;
                }
            }
            match dec {
                Decision::Play { inputs, .. } => {
                    let (_, ds) = apply_inputs(&mut st, &inputs);
                    dug += ds as u16;
                    locked += 1;
                }
                _ => break,
            }
        }
        assert!(found, "failed to find opening choice board for seed {}", seed);
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }
    if args.get(1).map(|s| s.as_str()) == Some("--cap6-full") {
        let seeds_path = &args[2];
        let count: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(16);
        run_cap6_full(seeds_path, count);
        return;
    }
    if args.get(1).map(|s| s.as_str()) == Some("--opening") {
        let seeds_path = &args[2];
        let out_path = &args[3];
        let start: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(0);
        let count: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(64);
        run_opening(seeds_path, out_path, start, count);
        return;
    }
    eprintln!("Usage: {} [--verify | --opening <seeds> <out> [start] [count] | --cap6-full <seeds> [count]]", args[0]);
    std::process::exit(1);
}

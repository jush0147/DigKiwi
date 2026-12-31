//! Unbiased Split-Half CRN Decomposition of WideV2 (48w) Single-Step Gap:
//!   Omniscient 1-Step Headroom vs Strict Next-5 Policy-Improvement Headroom
//!   vs Next-6 (1-Extra-Piece) Value on independent fresh OS-random 100L midgame boards.
//!
//! Usage:
//!   next5_bayes_gap --verify
//!   next5_bayes_gap <seeds_file> <out_jsonl> [start_idx=0] [count=64]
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

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }
    if args.len() < 3 {
        eprintln!("Usage: {} <seeds_file> <out_jsonl> [start_idx=0] [count=64]", args[0]);
        std::process::exit(1);
    }
    let seeds_text = fs::read_to_string(&args[1]).expect("read seeds");
    let seeds: Vec<u64> = seeds_text
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.trim().parse::<u64>().expect("parse u64 seed"))
        .collect();
    let out_path = &args[2];
    let start_idx: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(0);
    let count: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(seeds.len());
    let end_idx = (start_idx + count).min(seeds.len());

    let rules = Rc::new(Ruleset::jstris_180());
    let mut eng = Engine::new(Strategy::WideV2).expect("WideV2");
    eng.sample(4, 4);
    eng.learn();

    let file = fs::File::create(out_path).expect("create out_jsonl");
    let mut out = BufWriter::new(file);
    let t_all = Instant::now();

    for (bi, &seed) in seeds[start_idx..end_idx].iter().enumerate() {
        let mut st = Stacker::new(Rc::clone(&rules), Config::jstris_100l(Some(seed)));
        let rem_target = (25 + (seed % 51)) as u16; // 25..=75
        let mut dug = 0u16;
        let mut locked = 0u16;
        let mut mid_locks = 0usize;
        let mut mid_choice = 0usize;
        let mut found = false;

        while dug < 100 && !st.is_top_out() {
            let obs = make_obs(&st, 100, dug, locked);
            let dec = eng.decide(&obs, None).expect("decide");
            let topk: Vec<((u64, u8, u8), f64)> = eng.last_topk().to_vec();
            let top2 = eng.last_top2();
            if obs.remaining <= 85 && obs.remaining >= 20 {
                mid_locks += 1;
                if topk.len() >= 2 {
                    mid_choice += 1;
                }
            }
            if !found && obs.remaining <= rem_target && obs.remaining >= 20 && topk.len() >= 2 {
                if let Some(ctx) = top2 {
                    let cands: Vec<(u64, u8, u8)> = topk.iter().map(|x| x.0).collect();
                    let gaps: Vec<f64> = topk.iter().map(|x| x.1).collect();
                    let t0 = Instant::now();
                    let (costs_a, q7_a, ov_a) =
                        eng.eval_topk_crn(&ctx, &cands, &SPEC_A).expect("eval A");
                    let (costs_b, q7_b, ov_b) =
                        eng.eval_topk_crn(&ctx, &cands, &SPEC_B).expect("eval B");
                    let ms = t0.elapsed().as_secs_f64() * 1000.0;

                    let rec = serde_json::json!({
                        "seed": seed,
                        "locked": locked,
                        "rem": obs.remaining,
                        "g": obs.garbage_rows,
                        "raw_mask": ctx.raw_mask,
                        "mid_locks": mid_locks,
                        "mid_choice": mid_choice,
                        "k": cands.len(),
                        "wide_gaps_milli": gaps,
                        "costs_a": costs_a,
                        "costs_b": costs_b,
                        "q7_a": q7_a,
                        "q7_b": q7_b,
                        "ov_a": ov_a,
                        "ov_b": ov_b,
                        "eval_ms": ms,
                    });
                    writeln!(out, "{}", rec).unwrap();
                    out.flush().unwrap();
                    eprintln!(
                        "[{}/{}] seed={} rem={} K={} ov={}+{} eval={:.1}s (tot {:.1}s)",
                        bi + 1,
                        end_idx - start_idx,
                        seed,
                        obs.remaining,
                        cands.len(),
                        ov_a,
                        ov_b,
                        ms / 1000.0,
                        t_all.elapsed().as_secs_f64()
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
        assert!(found, "failed to find choice board for seed {}", seed);
    }
}

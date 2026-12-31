//! Evaluate Ultra-Selective `gap <= 100 mr` CRN Verifiers on the 2,422-board choice exam.
//! Usage:
//!   usel100_exam --verify
//!   usel100_exam <4pps|deep> [skip=0] [take=all]
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::kite::selective::{RolloutSpec, FROZEN_V2_SPEC},
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    env,
    io::{self, BufRead, Write},
    rc::Rc,
    time::Instant,
};

const DEEP_SPEC: RolloutSpec = RolloutSpec {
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

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }
    let mode = args.get(1).expect("4pps or deep").as_str();
    let skip: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(0);
    let take: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(usize::MAX);

    let (spec, max_k, name_p00, name_p05) = match mode {
        "4pps" => (FROZEN_V2_SPEC, 4usize, "usel100_4pps_p00", "usel100_4pps_p05"),
        "deep" => (DEEP_SPEC, 6usize, "usel100_deep_p00", "usel100_deep_p05"),
        other => panic!("unknown mode: {}", other),
    };

    let mut eng = Engine::new(Strategy::WideV2).expect("WideV2");
    eng.sample(4, 4);
    eng.learn();

    let stdin = io::stdin();
    let mut out = io::BufWriter::new(io::stdout());
    let mut seen = 0usize;
    let mut done = 0usize;
    let mut trig = 0usize;
    let mut sw00 = 0usize;
    let mut sw05 = 0usize;
    let mut total_ms = 0.0f64;
    let mut max_ms = 0.0f64;
    let t0_all = Instant::now();

    for line in stdin.lock().lines() {
        let l = line.unwrap();
        if l.is_empty() { continue; }
        let p: Vec<&str> = l.split('\t').collect();
        if !p[2].contains(';') { continue; }
        if seen < skip {
            seen += 1;
            continue;
        }
        seen += 1;
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        let t0 = Instant::now();
        let base_dec = eng.decide(&o, None).unwrap();
        let mut dec_p00 = base_dec.clone();
        let mut dec_p05 = base_dec;

        let topk: Vec<((u64, u8, u8), f64)> = eng.last_topk().to_vec();
        if o.remaining > 14 && topk.len() >= 2 && topk[1].1 <= 100.0 {
            if let Some(ctx) = eng.last_top2() {
                let mut cands = Vec::new();
                let mut gaps = Vec::new();
                for &(after, g) in topk.iter().take(max_k) {
                    if g <= 100.0 || cands.is_empty() {
                        cands.push(after);
                        gaps.push(g);
                    }
                }
                if cands.len() >= 2 {
                    trig += 1;
                    let (costs, _, _) = eng.eval_topk_crn(&ctx, &cands, &spec).unwrap();
                    let m = costs.len() as f64;
                    let means: Vec<f64> = (0..cands.len())
                        .map(|j| costs.iter().map(|w| w[j]).sum::<f64>() / m)
                        .collect();
                    let best00 = (0..cands.len())
                        .min_by(|&a, &b| means[a].partial_cmp(&means[b]).unwrap())
                        .unwrap();
                    let best05 = (0..cands.len())
                        .min_by(|&a, &b| {
                            (means[a] + 0.5 * gaps[a])
                                .partial_cmp(&(means[b] + 0.5 * gaps[b]))
                                .unwrap()
                        })
                        .unwrap();
                    if best00 != 0 {
                        if let Some(d) = eng.decision_for_topk(&o, best00) {
                            dec_p00 = d;
                            sw00 += 1;
                        }
                    }
                    if best05 != 0 {
                        if let Some(d) = eng.decision_for_topk(&o, best05) {
                            dec_p05 = d;
                            sw05 += 1;
                        }
                    }
                }
            }
        }
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        total_ms += ms;
        if ms > max_ms { max_ms = ms; }

        writeln!(
            out,
            "{}\t{}\t{}\t{}\t{}\t{}={:.2} {}\t{}={:.2} {}",
            p[0], p[1], p[2], p[3], p[4],
            name_p00, ms, serde_json::to_string(&dec_p00).unwrap(),
            name_p05, ms, serde_json::to_string(&dec_p05).unwrap()
        ).unwrap();
        done += 1;
        if done % 300 == 0 || done == take {
            eprintln!(
                "[{}] {}/{} (trig={}, sw00={}, sw05={}, mean={:.1}ms, max={:.1}ms, {:.1}s)",
                mode, done, take.min(2422), trig, sw00, sw05,
                total_ms / done as f64, max_ms, t0_all.elapsed().as_secs_f64()
            );
        }
        if done >= take { break; }
    }
    out.flush().unwrap();
}

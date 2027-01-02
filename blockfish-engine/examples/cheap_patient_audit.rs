//! Audit of 15x faster Cheap Patient (lite.bin CHEAP trials + #285 exponential-tilt tail objective) for 4 PPS.
//! Usage:
//!   cheap_patient_audit --verify
//!   THREADS=1 cheap_patient_audit arm1 arm2 ... < seeds
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, SteadySpend, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc, time::{Duration, Instant}};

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

fn make_engine(arm: &str, threads: usize) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, threads);
    e.learn();
    match arm {
        "plain" => (),
        "steady_36" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { cap: 36, threads, ..SteadySpend::CHEAP });
        }
        "cheap_tilt135_36" => {
            e.even();
            e.fill();
            e.patience_cheap(999, 165, 4, 36, threads, Duration::ZERO);
        }
        "cheap_tilt167_36" => {
            e.even();
            e.fill();
            e.patience_cheap(999, 156, 4, 36, threads, Duration::ZERO);
        }
        "cheap_tilt135_100ms" => {
            e.even();
            e.fill();
            e.patience_cheap(999, 165, 4, 80, threads, Duration::from_millis(100));
        }
        "usual_luck_180" => {
            e.even();
            e.fill();
            e.patience(180, 165, threads, Duration::from_secs(10));
        }
        "cheap_luck_180" => {
            e.even();
            e.fill();
            e.patience_cheap(180, 165, 4, 80, threads, Duration::from_millis(100));
        }
        "cheap_refit_36" => {
            e.even();
            e.fill();
            e.patience_cheap_refit(999, 165, 4, 36, threads, Duration::ZERO);
        }
        "cheap_refit_100ms" => {
            e.even();
            e.fill();
            e.patience_cheap_refit(999, 165, 4, 80, threads, Duration::from_millis(100));
        }
        "cheap_refit_luck_180" => {
            e.even();
            e.fill();
            e.patience_cheap_refit(180, 165, 4, 80, threads, Duration::from_millis(100));
        }
        other => panic!("unknown arm: {}", other),
    }
    e
}

fn play_one(rules: &Rc<Ruleset>, arm: &str, seed: u64, threads: usize) -> (u16, f64, f64, u32, u64, u64) {
    let mut e = make_engine(arm, threads);
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let (mut dug, mut locks, mut time, mut worst, mut over, mut hash) =
        (0u16, 0u16, 0f64, 0f64, 0u32, 0xcbf29ce484222325u64);
    while dug < 100 {
        let o = observe(&st, dug, locks);
        let t0 = Instant::now();
        let d = e.decide(&o, None);
        let dt = t0.elapsed().as_secs_f64();
        time += dt;
        worst = worst.max(dt);
        over += (dt > 0.25) as u32;
        let Ok(Decision::Play { mut inputs, piece, row, column, rotation }) = d else {
            locks = 999;
            break;
        };
        for b in [piece as u8, row as u8, column as u8, rotation] {
            hash = (hash ^ b as u64).wrapping_mul(0x100000001b3);
        }
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug < 100 && st.is_top_out() {
            locks = 999;
            break;
        }
    }
    (locks, time, worst * 1000.0, over, e.patient_plays(), hash)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let rules = Rc::new(Ruleset::jstris_180());
    if args.first().map(|s| s.as_str()) == Some("--verify") {
        let (l, s, _, _, _, h) = play_one(&rules, "plain", 7846402816084111374, 4);
        println!("VERIFY #265 plain(7846402816084111374) = {l} locks ({s:.2}s, hash={h:016x})");
        assert_eq!(l, 184);
        let (l1, _, _, _, p1, h1) = play_one(&rules, "cheap_refit_36", 101, 1);
        let (l4, _, _, _, p4, h4) = play_one(&rules, "cheap_refit_36", 101, 4);
        println!("VERIFY cheap_refit_36(101): 1t={l1} ({p1} plays, {h1:016x}), 4t={l4} ({p4} plays, {h4:016x})");
        assert_eq!((l1, p1, h1), (l4, p4, h4), "thread determinism mismatch");
        return;
    }
    let threads: usize = std::env::var("THREADS").map_or(4, |x| x.parse().unwrap());
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let seed: u64 = trimmed.parse().unwrap();
        for arm in &args {
            let (locks, time, worst_ms, over, plays, hash) = play_one(&rules, arm, seed, threads);
            println!("{arm},{seed},{locks},{time:.2},{worst_ms:.0},{over},{plays},{hash:016x}");
        }
    }
}

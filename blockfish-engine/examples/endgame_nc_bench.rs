//! Paired real-100L endgame benchmark (`rem <= 14`) comparing:
//!   eg_base:  shipped Engine::new(Strategy::WideV2)
//!   eg_pure:  shipped + exact-completion NC rollout (rem<=14, gap<=450, diff_locks < -0.15)
//!   eg_prior: shipped + exact-completion NC rollout (rem<=14, gap<=450, diff_locks + 0.5*gap_rows < 0)
//! Plays identical prefix with shipped WideV2 until first entry into `rem <= 14`,
//! then forks the exact live Stacker state for all players (zero prefix variance).
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    io::{self, Write},
    rc::Rc,
    time::Instant,
};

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

fn verify_shipped_parity() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
    engine.sample(4, 4);
    engine.learn();
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(7846402816084111374)));
    let (mut dug, mut locks) = (0u16, 0u16);
    while dug < 100 {
        let obs = observe(&st, dug, locks);
        let Ok(Decision::Play { mut inputs, .. }) = engine.decide(&obs, None) else {
            panic!("shipped parity failed at lock {}", locks);
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug >= 100 {
            break;
        }
        assert!(!st.is_top_out());
    }
    assert_eq!(locks, 184);
    eprintln!("VERIFY OK: shipped(7846402816084111374) == 184 (0 topouts)");
}

fn finish_endgame(mut st: Stacker, mut dug: u16, start_locks: u16, mode: u8) -> (u16, u8, f64, f64, usize, usize, usize) {
    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    engine.sample(4, 4);
    engine.learn();
    engine.set_endgame_nc(mode);
    let mut locks = start_locks;
    let mut sum_ms = 0.0;
    let mut max_ms = 0.0f64;
    let mut over250 = 0usize;
    let mut steps = 0usize;
    while dug < 100 {
        let obs = observe(&st, dug, locks);
        let t0 = Instant::now();
        let dec = engine.decide(&obs, None);
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        sum_ms += ms;
        max_ms = max_ms.max(ms);
        if ms > 250.0 {
            over250 += 1;
        }
        steps += 1;
        let Ok(Decision::Play { mut inputs, .. }) = dec else {
            return (locks - start_locks, 1, sum_ms / steps.max(1) as f64, max_ms, over250, 0, 0);
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug >= 100 {
            break;
        }
        if st.is_top_out() {
            return (locks - start_locks, 1, sum_ms / steps.max(1) as f64, max_ms, over250, 0, 0);
        }
    }
    let (trig, sw) = engine.selective_stats();
    (locks - start_locks, 0, sum_ms / steps.max(1) as f64, max_ms, over250, trig, sw)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--verify") {
        verify_shipped_parity();
        if args.len() == 1 {
            return;
        }
    }
    let v2eg = args.iter().any(|a| a == "--v2eg");
    let seeds: Vec<u64> = args
        .iter()
        .filter(|a| !a.starts_with("--"))
        .map(|s| s.parse().expect("seed u64"))
        .collect();

    let mut out = io::stdout();
    if std::env::var("HEADER").map_or(true, |v| v != "0") {
        if v2eg {
            writeln!(
                out,
                "seed,entry_rem,entry_locks,\
                 base_eg,base_top,base_ms,base_max,base_o250,\
                 v2eg_eg,v2eg_top,v2eg_ms,v2eg_max,v2eg_o250,v2eg_trig,v2eg_sw"
            )
            .unwrap();
        } else {
            writeln!(
                out,
                "seed,entry_rem,entry_locks,\
                 base_eg,base_top,base_ms,base_max,base_o250,\
                 pure_eg,pure_top,pure_ms,pure_max,pure_o250,pure_trig,pure_sw,\
                 prior_eg,prior_top,prior_ms,prior_max,prior_o250,prior_trig,prior_sw"
            )
            .unwrap();
        }
    }

    let rules = Rc::new(Ruleset::jstris_180());
    let mut prefix_engine = Engine::new(Strategy::WideV2).unwrap();
    prefix_engine.sample(4, 4);
    prefix_engine.learn();
    prefix_engine.set_funnel(true); // fast prefix to reach rem <= 14; identical for all endgame players!

    for &seed in &seeds {
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks) = (0u16, 0u16);
        let mut ok = true;
        while dug < 86 {
            let obs = observe(&st, dug, locks);
            let Ok(Decision::Play { mut inputs, .. }) = prefix_engine.decide(&obs, None) else {
                ok = false;
                break;
            };
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1;
            if st.is_top_out() {
                ok = false;
                break;
            }
        }
        if !ok || dug >= 100 {
            continue;
        }
        if v2eg {
            let b = finish_endgame(st.clone(), dug, locks, 0);
            let v = finish_endgame(st, dug, locks, 3);
            writeln!(
                out,
                "{},{},{},{},{},{:.2},{:.2},{},{},{},{:.2},{:.2},{},{},{}",
                seed,
                100 - dug,
                locks,
                b.0, b.1, b.2, b.3, b.4,
                v.0, v.1, v.2, v.3, v.4, v.5, v.6
            )
            .unwrap();
        } else {
            let b = finish_endgame(st.clone(), dug, locks, 0);
            let p = finish_endgame(st.clone(), dug, locks, 1);
            let r = finish_endgame(st, dug, locks, 2);
            writeln!(
                out,
                "{},{},{},{},{},{:.2},{:.2},{},{},{},{:.2},{:.2},{},{},{},{},{},{:.2},{:.2},{},{},{}",
                seed,
                100 - dug,
                locks,
                b.0, b.1, b.2, b.3, b.4,
                p.0, p.1, p.2, p.3, p.4, p.5, p.6,
                r.0, r.1, r.2, r.3, r.4, r.5, r.6
            )
            .unwrap();
        }
        out.flush().unwrap();
    }
}

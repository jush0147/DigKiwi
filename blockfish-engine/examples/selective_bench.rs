//! Formal paired 100L blind benchmark:
//!   fun_base: shipped Engine::new(Strategy::WideV2) + #246 funnel (192->48, F=24)
//!   sel_v2:   fun_base + frozen V2_2step_16w_4pps selective non-clairvoyant verifier (rem > 14, gap <= 250 mrow)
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
        assert!(!st.is_top_out(), "shipped parity topout at lock {}", locks);
    }
    assert_eq!(
        locks, 184,
        "shipped(7846402816084111374) expected 184, got {}",
        locks
    );
    eprintln!("VERIFY OK: shipped(7846402816084111374) == 184 (0 topouts)");
}

struct GameRes {
    locks: u16,
    topout: bool,
    mean_ms: f64,
    p95_ms: f64,
    max_ms: f64,
    over250: usize,
    triggers: usize,
    switches: usize,
}

fn run_game(seed: u64, mode: u8) -> GameRes {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
    engine.sample(4, 4);
    engine.learn();
    engine.set_funnel(true);
    match mode {
        1 => engine.set_selective_v2(true),
        2 => engine.set_selective_v3(true),
        _ => {}
    }

    let mut st = Stacker::new(rules, Config::jstris_100l(Some(seed)));
    let (mut dug, mut locks) = (0u16, 0u16);
    let mut topout = false;
    let mut times = Vec::with_capacity(220);
    let mut over250 = 0usize;

    while dug < 100 {
        let obs = observe(&st, dug, locks);
        let t0 = Instant::now();
        let dec = engine.decide(&obs, None);
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        times.push(ms);
        if ms > 250.0 {
            over250 += 1;
        }
        let Ok(Decision::Play { mut inputs, .. }) = dec else {
            topout = true;
            break;
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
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
    let (triggers, switches) = engine.selective_stats();
    times.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let n = times.len().max(1);
    let mean_ms = times.iter().sum::<f64>() / n as f64;
    let p95_ms = times[(0.95 * n as f64) as usize].min(*times.last().unwrap_or(&0.0));
    let max_ms = *times.last().unwrap_or(&0.0);
    GameRes {
        locks,
        topout,
        mean_ms,
        p95_ms,
        max_ms,
        over250,
        triggers,
        switches,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--verify") {
        verify_shipped_parity();
        if args.len() == 1 {
            return;
        }
    }
    let mode: u8 = if args.iter().any(|a| a == "--v3") { 2 } else { 1 };
    let seeds: Vec<u64> = args
        .iter()
        .filter(|a| !a.starts_with("--"))
        .map(|s| s.parse().expect("seed u64"))
        .collect();

    let mut out = io::stdout();
    if std::env::var("HEADER").map_or(true, |v| v != "0") {
        writeln!(
            out,
            "seed,base_locks,base_topout,base_mean_ms,base_max_ms,base_over250,\
             sel_locks,sel_topout,sel_mean_ms,sel_p95_ms,sel_max_ms,sel_over250,sel_triggers,sel_switches"
        )
        .unwrap();
    }

    for &seed in &seeds {
        let b = run_game(seed, 0);
        let s = run_game(seed, mode);
        writeln!(
            out,
            "{},{},{},{:.2},{:.2},{},{},{},{:.2},{:.2},{:.2},{},{},{}",
            seed,
            b.locks,
            usize::from(b.topout),
            b.mean_ms,
            b.max_ms,
            b.over250,
            s.locks,
            usize::from(s.topout),
            s.mean_ms,
            s.p95_ms,
            s.max_ms,
            s.over250,
            s.triggers,
            s.switches
        )
        .unwrap();
        out.flush().unwrap();
    }
}

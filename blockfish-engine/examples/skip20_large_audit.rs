//! Large-sample exact coupled paired audit: `skip20_c36` vs `skip0_c36`.
//! Exploits exact coupling: both arms are bit-identical for all locks >= 20, so if `skip0_c36`
//! makes 0 steady switches during locks 0..19, both games are mathematically identical (`diff = 0`).
//! Usage:
//!   skip20_large_audit --verify
//!   THREADS=1 skip20_large_audit < seeds
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, SteadySpend, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc};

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

fn make_engine(min_locked: u16, threads: usize) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, threads);
    e.learn();
    e.even();
    e.fill();
    e.steady(SteadySpend {
        cap: 36,
        min_locked,
        threads,
        ..SteadySpend::CHEAP
    });
    e
}

fn play_uncoupled(rules: &Rc<Ruleset>, seed: u64, min_locked: u16, threads: usize) -> (u16, bool, u64) {
    let mut e = make_engine(min_locked, threads);
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let (mut dug, mut locks, mut hash) = (0u16, 0u16, 0xcbf29ce484222325u64);
    while dug < 100 {
        let o = observe(&st, dug, locks);
        let Ok(Decision::Play { mut inputs, piece, row, column, rotation }) = e.decide(&o, None) else {
            return (999, true, hash);
        };
        for b in [piece as u8, row as u8, column as u8, rotation] {
            hash = (hash ^ b as u64).wrapping_mul(0x100000001b3);
        }
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug < 100 && st.is_top_out() {
            return (999, true, hash);
        }
    }
    (locks, false, hash)
}

struct CoupledOut {
    diverged_at: i32,
    locks0: u16,
    locks20: u16,
    diff: i32,
    topouts: u8,
}

fn run_coupled(rules: &Rc<Ruleset>, seed: u64, threads: usize) -> CoupledOut {
    let mut e0 = make_engine(0, threads);
    let mut st0 = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut dug0 = 0u16;
    let mut locks0 = 0u16;
    let mut prefix_moves: Vec<Vec<Input>> = Vec::with_capacity(20);
    let mut diverged_at: i32 = -1;
    let mut top0 = false;

    while dug0 < 100 {
        if locks0 == 20 && diverged_at < 0 {
            // Zero steady switches in locks 0..19 -> mathematically identical game!
            return CoupledOut {
                diverged_at: -1,
                locks0: 0,
                locks20: 0,
                diff: 0,
                topouts: 0,
            };
        }
        let o = observe(&st0, dug0, locks0);
        let sw_before = e0.steady_switches();
        let Ok(Decision::Play { mut inputs, .. }) = e0.decide(&o, None) else {
            top0 = true;
            locks0 = 999;
            break;
        };
        let sw_after = e0.steady_switches();
        if diverged_at < 0 && locks0 < 20 && sw_after > sw_before {
            diverged_at = locks0 as i32;
        }
        assert_eq!(inputs.pop(), Some(Input::HD));
        if diverged_at < 0 {
            prefix_moves.push(inputs.clone());
        }
        st0.run(inputs);
        dug0 += st0.hard_drop().1 as u16;
        locks0 += 1;
        if dug0 < 100 && st0.is_top_out() {
            top0 = true;
            locks0 = 999;
            break;
        }
    }

    if diverged_at < 0 {
        return CoupledOut {
            diverged_at: -1,
            locks0,
            locks20: locks0,
            diff: 0,
            topouts: u8::from(top0) * 2,
        };
    }

    // Replay exact shared prefix 0..diverged_at on a fresh Stacker, then finish with skip20_c36.
    let mut st20 = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut dug20 = 0u16;
    let mut locks20 = 0u16;
    for inp in prefix_moves {
        st20.run(inp);
        dug20 += st20.hard_drop().1 as u16;
        locks20 += 1;
    }
    assert_eq!(locks20 as i32, diverged_at);

    let mut e20 = make_engine(20, threads);
    let mut top20 = false;
    while dug20 < 100 {
        let o = observe(&st20, dug20, locks20);
        let Ok(Decision::Play { mut inputs, .. }) = e20.decide(&o, None) else {
            top20 = true;
            locks20 = 999;
            break;
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st20.run(inputs);
        dug20 += st20.hard_drop().1 as u16;
        locks20 += 1;
        if dug20 < 100 && st20.is_top_out() {
            top20 = true;
            locks20 = 999;
            break;
        }
    }

    CoupledOut {
        diverged_at,
        locks0,
        locks20,
        diff: locks20 as i32 - locks0 as i32,
        topouts: u8::from(top0) + u8::from(top20),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let rules = Rc::new(Ruleset::jstris_180());
    if args.first().map(|s| s.as_str()) == Some("--verify") {
        // 1. #265 parity
        let mut ep = Engine::new(Strategy::WideV2).unwrap();
        ep.sample(4, 4);
        ep.learn();
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(7846402816084111374)));
        let (mut dug, mut locks) = (0u16, 0u16);
        while dug < 100 {
            let o = observe(&st, dug, locks);
            let Ok(Decision::Play { mut inputs, .. }) = ep.decide(&o, None) else { panic!("no play") };
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1;
        }
        println!("VERIFY #265 plain(7846402816084111374) = {locks} locks");
        assert_eq!(locks, 184);

        // 2. Exact coupled equivalence proof on 2 seeds from #434
        for seed in [16366769081210347095u64, 14714965445174270756u64] {
            let (u0, t0, h0) = play_uncoupled(&rules, seed, 0, 4);
            let (u20, t20, h20) = play_uncoupled(&rules, seed, 20, 4);
            let c = run_coupled(&rules, seed, 4);
            println!(
                "VERIFY coupled({seed}): uncoupled=({u0},{u20},diff={},same={}) coupled=(div={},l0={},l20={},diff={})",
                u20 as i32 - u0 as i32,
                h0 == h20,
                c.diverged_at,
                c.locks0,
                c.locks20,
                c.diff
            );
            assert!(!t0 && !t20 && c.topouts == 0);
            assert_eq!(c.diff, u20 as i32 - u0 as i32, "coupled diff mismatch");
            if c.diverged_at < 0 {
                assert_eq!(h0, h20, "short-circuit claimed same but hashes differed");
            } else {
                assert_eq!((c.locks0, c.locks20), (u0, u20), "coupled locks mismatch");
            }
        }
        return;
    }

    let threads: usize = std::env::var("THREADS").map_or(1, |x| x.parse().unwrap());
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let seed: u64 = trimmed.parse().unwrap();
        let c = run_coupled(&rules, seed, threads);
        let tag = if c.diverged_at < 0 { "same" } else { "div" };
        println!("{seed},{tag},{},{},{},{},{}", c.diverged_at, c.locks0, c.locks20, c.diff, c.topouts);
    }
}

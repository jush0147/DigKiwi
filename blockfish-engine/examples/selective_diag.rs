//! Phase 1 Diagnostic: 4-PPS latency vs non-clairvoyant accuracy Pareto frontier
//! for selective CRN rollout verifiers on real mid-game close-gap boards.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::kite::selective::RolloutSpec,
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    convert::TryInto,
    io::{self, Write},
    rc::Rc,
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
            panic!("shipped parity failed: NoMove/Stop at lock {}", locks);
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        dug += st.hard_drop().1 as u16;
        locks += 1;
        if dug >= 100 {
            break;
        }
        assert!(!st.is_top_out(), "shipped parity failed: topout at lock {}", locks);
    }
    assert_eq!(
        locks, 184,
        "shipped(7846402816084111374) expected 184, got {}",
        locks
    );
    eprintln!("VERIFY OK: shipped(7846402816084111374) == 184 (0 topouts)");
}

fn specs() -> [(&'static str, RolloutSpec); 7] {
    [
        (
            "RefA",
            RolloutSpec {
                steps: 4,
                worlds: 16,
                inner_w: 160,
                inner_worlds: 12,
                inner_width: 48,
                inner_h: 8,
                inner_final: 12,
                settle_w: 192,
                settle_worlds: 24,
                settle_width: 96,
                settle_h: 10,
                settle_final: 16,
                seed_salt: 0x1111_2222_3333_4444,
            },
        ),
        (
            "RefB",
            RolloutSpec {
                steps: 4,
                worlds: 16,
                inner_w: 160,
                inner_worlds: 12,
                inner_width: 48,
                inner_h: 8,
                inner_final: 12,
                settle_w: 192,
                settle_worlds: 24,
                settle_width: 96,
                settle_h: 10,
                settle_final: 16,
                seed_salt: 0x2222_3333_4444_5555,
            },
        ),
        (
            "V1_1step_16w_4pps",
            RolloutSpec {
                steps: 1,
                worlds: 16,
                inner_w: 64,
                inner_worlds: 6,
                inner_width: 28,
                inner_h: 7,
                inner_final: 8,
                settle_w: 96,
                settle_worlds: 8,
                settle_width: 48,
                settle_h: 9,
                settle_final: 12,
                seed_salt: 0x3333_4444_5555_6666,
            },
        ),
        (
            "V2_2step_16w_4pps",
            RolloutSpec {
                steps: 2,
                worlds: 16,
                inner_w: 64,
                inner_worlds: 6,
                inner_width: 28,
                inner_h: 7,
                inner_final: 8,
                settle_w: 96,
                settle_worlds: 8,
                settle_width: 48,
                settle_h: 9,
                settle_final: 12,
                seed_salt: 0x4444_5555_6666_7777,
            },
        ),
        (
            "V3_4step_12w_4pps",
            RolloutSpec {
                steps: 4,
                worlds: 12,
                inner_w: 64,
                inner_worlds: 6,
                inner_width: 28,
                inner_h: 7,
                inner_final: 8,
                settle_w: 96,
                settle_worlds: 8,
                settle_width: 48,
                settle_h: 9,
                settle_final: 12,
                seed_salt: 0x5555_6666_7777_8888,
            },
        ),
        (
            "V4_4step_8w_med_4pps",
            RolloutSpec {
                steps: 4,
                worlds: 8,
                inner_w: 96,
                inner_worlds: 8,
                inner_width: 36,
                inner_h: 8,
                inner_final: 12,
                settle_w: 96,
                settle_worlds: 10,
                settle_width: 48,
                settle_h: 10,
                settle_final: 12,
                seed_salt: 0x6666_7777_8888_9999,
            },
        ),
        (
            "V5_2step_12w_str_4pps",
            RolloutSpec {
                steps: 2,
                worlds: 12,
                inner_w: 128,
                inner_worlds: 10,
                inner_width: 44,
                inner_h: 8,
                inner_final: 12,
                settle_w: 128,
                settle_worlds: 10,
                settle_width: 56,
                settle_h: 10,
                settle_final: 12,
                seed_salt: 0x7777_8888_9999_AAAA,
            },
        ),
    ]
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--verify") {
        verify_shipped_parity();
        if args.len() == 1 {
            return;
        }
    }
    let seeds: Vec<u64> = args
        .iter()
        .filter(|a| !a.starts_with("--"))
        .map(|s| s.parse().expect("seed u64"))
        .collect();
    let max_per_game: usize = std::env::var("MAX_PER_GAME")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(10);
    let max_gap: f64 = std::env::var("MAX_GAP")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(350.0);

    let all_specs = specs();
    if std::env::var("HEADER").map_or(true, |v| v != "0") {
        let mut hdr = String::from("seed,lock,rem,gap_milli,base_ms");
        for (name, _) in &all_specs {
            hdr.push_str(&format!(",{0}_diff,{0}_se,{0}_ovf,{0}_ms", name));
        }
        println!("{}", hdr);
    }

    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("WideV2");
    engine.sample(4, 4);
    engine.learn();
    engine.set_funnel(true);

    let mut out = io::stdout();
    for &seed in &seeds {
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks) = (0u16, 0u16);
        let mut sampled = 0usize;
        let mut last_sampled_lock = 0u16;
        while dug < 100 {
            let obs = observe(&st, dug, locks);
            let Ok(Decision::Play { mut inputs, .. }) = engine.decide(&obs, None) else {
                break;
            };
            if sampled < max_per_game && locks >= last_sampled_lock.saturating_add(8) {
                if let Some(ctx) = engine.last_top2() {
                    if ctx.gap_milli <= max_gap {
                        let mut line = format!(
                            "{},{},{},{:.2},{:.2}",
                            seed, locks, ctx.rem, ctx.gap_milli, ctx.base_ms
                        );
                        for (_, spec) in &all_specs {
                            let res = engine.eval_rollout_pair(&ctx, spec).unwrap();
                            line.push_str(&format!(
                                ",{:.2},{:.2},{},{:.2}",
                                res.mean_diff_milli, res.se_diff_milli, res.overflows, res.elapsed_ms
                            ));
                        }
                        writeln!(out, "{}", line).unwrap();
                        out.flush().unwrap();
                        sampled += 1;
                        last_sampled_lock = locks;
                    }
                }
            }
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1;
            if dug >= 100 || st.is_top_out() {
                break;
            }
        }
        eprintln!("seed {} done: locks={} sampled={}", seed, locks, sampled);
    }
}

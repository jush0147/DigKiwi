//! Forensic first-divergence census on all 72 non-tied <=172 god runs from Opus's 6,048-game run.
//! At the exact board where sel_v2 first diverges from sel_wide, classifies whether
//! sel_lin (exact #246 linear [192,144,96,48]) and sel_wide_f24 (width=256, FINAL=24)
//! agree with sel_wide or sel_v2.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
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
    eprintln!("VERIFY OK: shipped(7846402816084111374) == 184");
}

fn make_engine(mode: u8, sel: bool) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, 4);
    e.learn();
    e.set_funnel_mode(mode);
    e.set_selective_v2(sel);
    e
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

    let rules = Rc::new(Ruleset::jstris_180());
    let mut e_wide = make_engine(0, true);
    let mut e_v2 = make_engine(1, true);
    let mut e_lin = make_engine(2, true);
    let mut e_wf24 = make_engine(3, true);
    // Also check without selective verifier to see if base beam disagreed or verifier flipped it
    let mut e_wide_nosel = make_engine(0, false);
    let mut e_v2_nosel = make_engine(1, false);

    let mut out = io::stdout();
    writeln!(
        out,
        "seed,div_lock,div_rem,div_cap,wide_gap,v2_gap,base_differ,lin_eq_wide,wf24_eq_wide"
    )
    .unwrap();

    for &seed in &seeds {
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks) = (0u16, 0u16);
        let mut found = false;
        while dug < 100 {
            let obs = observe(&st, dug, locks);
            let d_wide = e_wide.decide(&obs, None).unwrap();
            let d_v2 = e_v2.decide(&obs, None).unwrap();
            if d_wide != d_v2 {
                let g = obs.garbage_rows as usize;
                let cap_cells: u32 = obs.rows[g..].iter().map(|r| r.count_ones()).sum();
                let g_wide = e_wide.last_top2().map_or(-1.0, |c| c.gap_milli);
                let g_v2 = e_v2.last_top2().map_or(-1.0, |c| c.gap_milli);
                let d_lin = e_lin.decide(&obs, None).unwrap();
                let d_wf24 = e_wf24.decide(&obs, None).unwrap();
                let d_wn = e_wide_nosel.decide(&obs, None).unwrap();
                let d_vn = e_v2_nosel.decide(&obs, None).unwrap();
                writeln!(
                    out,
                    "{},{},{},{},{:.1},{:.1},{},{},{}",
                    seed,
                    locks,
                    100 - dug,
                    cap_cells,
                    g_wide,
                    g_v2,
                    usize::from(d_wn != d_vn),
                    usize::from(d_lin == d_wide),
                    usize::from(d_wf24 == d_wide)
                )
                .unwrap();
                out.flush().unwrap();
                found = true;
                break;
            }
            let Decision::Play { mut inputs, .. } = d_wide else {
                break;
            };
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1;
            if dug >= 100 || st.is_top_out() {
                break;
            }
        }
        if !found {
            writeln!(out, "{},-1,-1,0,-1.0,-1.0,0,1,1", seed).unwrap();
            out.flush().unwrap();
        }
    }
}

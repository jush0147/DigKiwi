//! Offline calibration collector for refitting Cheap Patient's 14-parameter Prior (CHEAP_NEAR / CHEAP_FAR).
//! Plays 100L games with WideV2 (even+fill+learn), samples midgame boards every STRIDE locks (locked >= 12, remaining >= 18),
//! and evaluates all candidate first locks on N_CHEAP CHEAP (lite.bin) futures and N_USUAL independent USUAL (net.bin) futures.
//! Output format matches research/headroom/lucky.py (milli-rows):
//!   seed \t lock \t remaining \t garbage_rows \t word;c_off;c_in;u_off;u_in \t ...
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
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

fn fmt_mr(vals: &[[f64; 2]], col: usize) -> String {
    vals.iter()
        .map(|v| format!("{:.1}", v[col] * 1000.0))
        .collect::<Vec<_>>()
        .join(",")
}

fn main() {
    let threads: usize = std::env::var("THREADS").map_or(4, |x| x.parse().unwrap());
    let n_cheap: usize = std::env::var("N_CHEAP").map_or(48, |x| x.parse().unwrap());
    let n_usual: usize = std::env::var("N_USUAL").map_or(24, |x| x.parse().unwrap());
    let stride: u16 = std::env::var("STRIDE").map_or(6, |x| x.parse().unwrap());
    let rules = Rc::new(Ruleset::jstris_180());
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, threads);
    e.learn();
    e.even();
    e.fill();

    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let seed: u64 = trimmed.parse().unwrap();
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks) = (0u16, 0u16);
        while dug < 100 {
            let o = observe(&st, dug, locks);
            let Ok(Decision::Play { mut inputs, .. }) = e.decide(&o, None) else {
                break;
            };
            if locks >= 12 && o.remaining >= 18 && locks % stride == 0 {
                if let Some(cands) = e.probe_cheap_and_usual(&o, n_cheap, n_usual, threads) {
                    let cols: Vec<String> = cands
                        .iter()
                        .map(|(w, c, u)| {
                            format!(
                                "{:.4};{};{};{};{}",
                                w,
                                fmt_mr(c, 0),
                                fmt_mr(c, 1),
                                fmt_mr(u, 0),
                                fmt_mr(u, 1)
                            )
                        })
                        .collect();
                    println!("{}\t{}\t{}\t{}\t{}", seed, locks, o.remaining, o.garbage_rows, cols.join("\t"));
                } else {
                    println!("{}\t{}\t{}\t{}\t0.0000;;;;", seed, locks, o.remaining, o.garbage_rows);
                }
            }
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1;
            if dug < 100 && st.is_top_out() {
                break;
            }
        }
    }
}

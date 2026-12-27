//! Offline 150-board Pareto audit of world_beam geometry & funnel schedules on real wide_v2_48_net.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, rc::Rc, time::Instant};

#[derive(Clone)]
struct SavedObs {
    obs: Observation,
    stock_inputs: Vec<Input>,
}

fn collect_obs(n_target: usize) -> Vec<SavedObs> {
    std::env::remove_var("KITE_PREFIX_W");
    std::env::remove_var("KITE_WIDTH");
    std::env::remove_var("KITE_LAST_W");
    std::env::remove_var("KITE_FUNNEL_END");
    std::env::remove_var("KITE_FINAL");

    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("engine");
    engine.sample(4, 4);
    engine.learn();

    let mut out = Vec::with_capacity(n_target);
    let mut gidx = 0u64;
    while out.len() < n_target {
        let seed = 0x4b1d92f3u64.wrapping_add(gidx.wrapping_mul(0x9e3779b97f4a7c15));
        gidx += 1;
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut remaining: u16 = 100;
        let mut locked: u16 = 0;
        while !st.is_top_out() && remaining > 18 && locked < 400 && out.len() < n_target {
            let mut rows = [0u16; 20];
            for ((i, j), _) in st.matrix() {
                rows[i as usize] |= 1 << j;
            }
            let obs = Observation {
                current: st.current_piece_type().expect("cur"),
                next: st.next().try_into().expect("5 previews"),
                hold: st.held(),
                garbage_rows: st.garbage_rows() as u16,
                remaining,
                locked,
                rows,
            };
            match engine.decide(&obs, None).expect("decide") {
                Decision::Play { mut inputs, .. } => {
                    if locked % 2 == 0 {
                        out.push(SavedObs {
                            obs: obs.clone(),
                            stock_inputs: inputs.clone(),
                        });
                    }
                    assert_eq!(inputs.pop(), Some(Input::HD));
                    st.run(inputs);
                    let dug = st.hard_drop().1 as u16;
                    remaining = remaining.saturating_sub(dug);
                    locked += 1;
                }
                _ => break,
            }
        }
    }
    out
}

fn main() {
    let n_obs: usize = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .unwrap_or(150);

    let t0 = Instant::now();
    eprintln!("Collecting {} real mid-game observations...", n_obs);
    let samples = collect_obs(n_obs);
    eprintln!("Collected {} observations in {:.1}s", samples.len(), t0.elapsed().as_secs_f64());

    // (name, prefix_w, width, funnel_end, last_w, final_n)
    let configs: Vec<(&str, usize, usize, usize, usize, usize)> = vec![
        ("stock_w256_f64",       768, 256,   0,   0, 64),
        ("w256_f24",             768, 256,   0,   0, 24),
        ("w256_last48_f24",      768, 256,   0,  48, 24),
        ("funnel_256_64_f24",    768, 256,  64,   0, 24),
        ("funnel_256_48_f24",    768, 256,  48,   0, 24),
        ("w192_last48_f24",      768, 192,   0,  48, 24),
        ("funnel_192_48_f24",    768, 192,  48,   0, 24),
        ("w160_last48_f24",      768, 160,   0,  48, 24),
        ("p512_f256_64_f24",     512, 256,  64,   0, 24),
        ("p512_w160_l48_f24",    512, 160,   0,  48, 24),
        ("w128_last48_f24",      768, 128,   0,  48, 24),
    ];

    let mut engine = Engine::new(Strategy::WideV2).expect("engine");
    engine.sample(4, 4);
    engine.learn();

    println!("\n=== World-Beam Geometry & Funnel Pareto Audit ({} mid-game boards, 4 cores) ===", samples.len());
    println!("{:<20} | {:>10} | {:>9} | {:>10}", "Config", "Agree (%)", "ms/lock", "Speedup");
    println!("{}", "-".repeat(60));

    let mut base_ms = 0.0f64;
    for &(name, pw, bw, fend, lw, fn_val) in &configs {
        std::env::set_var("KITE_PREFIX_W", pw.to_string());
        std::env::set_var("KITE_WIDTH", bw.to_string());
        std::env::set_var("KITE_FUNNEL_END", fend.to_string());
        std::env::set_var("KITE_LAST_W", lw.to_string());
        std::env::set_var("KITE_FINAL", fn_val.to_string());

        let mut agree = 0usize;
        let t_cfg = Instant::now();
        for s in &samples {
            if let Decision::Play { inputs, .. } = engine.decide(&s.obs, None).expect("decide") {
                if inputs == s.stock_inputs {
                    agree += 1;
                }
            }
        }
        let ms = t_cfg.elapsed().as_secs_f64() * 1000.0 / (samples.len() as f64);
        if base_ms == 0.0 {
            base_ms = ms;
        }
        println!(
            "{:<20} | {:>9.2}% | {:>8.2}ms | {:>+9.2}%",
            name,
            100.0 * (agree as f64) / (samples.len() as f64),
            ms,
            100.0 * (ms - base_ms) / base_ms
        );
    }
}

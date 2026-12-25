//! Offline Neon 100L driver. Only the public Observation reaches Engine.
mod common;
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Bound, Decision, Engine, Observation},
    Input, StackerExt,
};
use serde_json::json;
use std::{convert::TryInto, time::Instant};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let opt = common::Options::parse(true)?;
    let seed = opt.seed.ok_or("--seed is required")?;
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = !opt.uniform;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = Engine::new(opt.strategy)?;
    engine.sample(opt.samples, opt.threads);
    if opt.leaf {
        engine.learn()
    }
    if let Some(cap) = opt.adaptive_cap {
        engine.adaptive(cap, opt.adaptive_z, opt.adaptive_tol);
    }
    let mut remaining = 100;
    let mut locked = 0;
    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        if locked == opt.limit.unwrap_or(u16::MAX) {
            break "limit";
        }
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let obs = Observation {
            current: st.current_piece_type().ok_or("missing active piece")?,
            next: st.next().try_into()?,
            hold: st.held(),
            garbage_rows: st.garbage_rows() as u16,
            remaining,
            locked,
            rows,
        };
        let start = Instant::now();
        let decision = engine.decide(&obs, opt.bound)?;
        let elapsed = start.elapsed().as_micros() as u64;
        if opt.trace {
            println!(
                "{}",
                json!({
                    "observation": obs, "decision": decision, "wall_us": elapsed,
                    "worlds": engine.last_worlds(),
                    "deadline": st.deadline(), "spawned": st.garbage_spawned(),
                    "mask": obs.bag_mask()?, "upper_161": (Bound { target: 161 }).supply_upper(&obs)?
                })
            );
        }
        match decision {
            Decision::Stop { .. } => break "stop",
            Decision::NoMove => break "no_move",
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                remaining -= st.hard_drop().1 as u16;
                locked += 1;
            }
        }
    };
    println!(
        "{}",
        json!({
            "seed": seed.to_string(), "strategy": opt.strategy, "status": status,
            "source": if opt.uniform { "uniform" } else { "reject" },
            "bound": opt.bound.map(|b| b.target), "limit": opt.limit,
            "pieces": locked, "cleared": 100 - remaining,
        })
    );
    Ok(())
}

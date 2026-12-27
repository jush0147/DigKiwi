//! Offline Diagnostic Audit of Online Non-Clairvoyant Fast-Policy Rollout Reranking (Neon).
//! Collects real mid-game close decisions (rem > 18, top-2 gap < 200 milli-rows) from shipped
//! wide_v2_48_net and evaluates 6 fast non-clairvoyant rollout policies on independent CRN futures
//! against strong independent Eval Oracles (both H10+net and strict H4+leaf, with split-half).

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::rollout::{
        gen_futures_for_decision, rollout_pair_parallel, CloseDecision, FastPolicyConfig,
        FastRolloutEngine,
    },
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    convert::TryInto,
    fs::{self, File},
    io::{BufWriter, Write},
    path::Path,
    rc::Rc,
    time::Instant,
};

fn collect_close_decisions(target_n: usize) -> Vec<(u64, u16, CloseDecision)> {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("engine init");
    engine.sample(4, 4);
    engine.learn();

    let mut out = Vec::with_capacity(target_n);
    let mut game_idx = 0u64;
    while out.len() < target_n {
        let seed = 0x7a3b19c5u64
            .wrapping_add(game_idx.wrapping_mul(0x9e3779b97f4a7c15))
            ^ 0x517cc1b727220a95;
        game_idx += 1;
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut remaining: u16 = 100;
        let mut locked: u16 = 0;

        while !st.is_top_out() && remaining > 18 && locked < 400 && out.len() < target_n {
            let mut rows = [0u16; 20];
            for ((i, j), _) in st.matrix() {
                rows[i as usize] |= 1 << j;
            }
            let obs = Observation {
                current: st.current_piece_type().expect("missing piece"),
                next: st.next().try_into().expect("5 previews"),
                hold: st.held(),
                garbage_rows: st.garbage_rows() as u16,
                remaining,
                locked,
                rows,
            };
            let decision = engine.decide(&obs, None).expect("decide");
            if let Some(cd) = engine.last_close() {
                out.push((seed, locked, cd));
            }
            match decision {
                Decision::Play { mut inputs, .. } => {
                    assert_eq!(inputs.pop(), Some(Input::HD));
                    st.run(inputs);
                    let dug = st.hard_drop().1 as u16;
                    remaining = remaining.saturating_sub(dug);
                    locked += 1;
                }
                _ => break,
            }
        }
        eprintln!(
            "[collect] game {} done, collected {}/{} close decisions",
            game_idx,
            out.len(),
            target_n
        );
    }
    out
}

fn main() {
    let target_n: usize = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .unwrap_or(100);
    let out_path = std::env::args()
        .nth(2)
        .unwrap_or_else(|| "research/online_nc_rollout/diag_100.jsonl".to_string());

    if let Some(parent) = Path::new(&out_path).parent() {
        fs::create_dir_all(parent).expect("create_dir_all");
    }

    let t_all = Instant::now();
    eprintln!("Collecting {} mid-game close decisions from wide_v2_48_net...", target_n);
    let decisions = collect_close_decisions(target_n);
    eprintln!(
        "Collected {} close decisions in {:.1}s",
        decisions.len(),
        t_all.elapsed().as_secs_f64()
    );

    let mut engines: Vec<FastRolloutEngine> = (0..4).map(|_| FastRolloutEngine::new(true)).collect();

    let oracle_h10_cfg = FastPolicyConfig {
        name: "oracle_h10",
        depth: 6,
        width: 128,
        net_top: 32,
        use_leaf: true,
        fill_holes: false,
        diag_10_holes: true,
    };
    let oracle_h4_cfg = FastPolicyConfig {
        name: "oracle_h4",
        depth: 6,
        width: 128,
        net_top: 0,
        use_leaf: true,
        fill_holes: false,
        diag_10_holes: false,
    };

    let online_configs: Vec<(FastPolicyConfig, usize, usize)> = vec![
        (
            FastPolicyConfig {
                name: "R1_d2w8_T8_K48",
                depth: 2,
                width: 8,
                net_top: 0,
                use_leaf: true,
                fill_holes: false,
                diag_10_holes: false,
            },
            8,
            48,
        ),
        (
            FastPolicyConfig {
                name: "R2_d3w16_T8_K48",
                depth: 3,
                width: 16,
                net_top: 0,
                use_leaf: true,
                fill_holes: false,
                diag_10_holes: false,
            },
            8,
            48,
        ),
        (
            FastPolicyConfig {
                name: "R3_d4w24_T8_K48",
                depth: 4,
                width: 24,
                net_top: 0,
                use_leaf: true,
                fill_holes: false,
                diag_10_holes: false,
            },
            8,
            48,
        ),
        (
            FastPolicyConfig {
                name: "R4_d4w24_T12_K32",
                depth: 4,
                width: 24,
                net_top: 0,
                use_leaf: true,
                fill_holes: false,
                diag_10_holes: false,
            },
            12,
            32,
        ),
        (
            FastPolicyConfig {
                name: "R5_d4w32_T8_K32",
                depth: 4,
                width: 32,
                net_top: 0,
                use_leaf: true,
                fill_holes: false,
                diag_10_holes: false,
            },
            8,
            32,
        ),
        (
            FastPolicyConfig {
                name: "R6_d5w32_T8_K32",
                depth: 5,
                width: 32,
                net_top: 0,
                use_leaf: true,
                fill_holes: false,
                diag_10_holes: false,
            },
            8,
            32,
        ),
    ];

    let file = File::create(&out_path).expect("create out_path");
    let mut writer = BufWriter::new(file);

    for (idx, (seed, lock, dec)) in decisions.iter().enumerate() {
        // Two completely disjoint future sets: Eval (K=48, split 24+24) vs Online (K=48)
        let eval_seed = 0xE1A1_0000_0000u64 ^ ((idx as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15));
        let online_seed = 0x0A11_0000_0000u64 ^ ((idx as u64 + 1).wrapping_mul(0x517cc1b727220a95));

        let eval_futures = gen_futures_for_decision(dec, 48, 16, eval_seed, true);
        let online_futures = gen_futures_for_decision(dec, 48, 12, online_seed, true);

        // Split-half on Eval Oracle H10 (24 + 24) to measure oracle SNR directly
        let oh10_a = rollout_pair_parallel(&mut engines, dec, &eval_futures[..24], 16, &oracle_h10_cfg);
        let oh10_b = rollout_pair_parallel(&mut engines, dec, &eval_futures[24..48], 16, &oracle_h10_cfg);
        let oh4 = rollout_pair_parallel(&mut engines, dec, &eval_futures, 16, &oracle_h4_cfg);

        let mut online_map = serde_json::Map::new();
        for (cfg, steps, k) in &online_configs {
            let st = rollout_pair_parallel(&mut engines, dec, &online_futures[..*k], *steps, cfg);
            online_map.insert(
                cfg.name.to_string(),
                json!({
                    "dd": st.mean_d1 - st.mean_d0,
                    "dv": st.mean_v1 - st.mean_v0,
                    "ovf0": st.ovf0,
                    "ovf1": st.ovf1,
                    "ms": st.elapsed_ms,
                }),
            );
        }

        let rec = json!({
            "idx": idx,
            "seed": seed,
            "lock": lock,
            "rem": dec.rem,
            "g": dec.g,
            "dug0": dec.dug0,
            "dug1": dec.dug1,
            "gap_milli": dec.gap_milli,
            "oracle_h10_a": {
                "dd": oh10_a.mean_d1 - oh10_a.mean_d0,
                "dv": oh10_a.mean_v1 - oh10_a.mean_v0,
                "ovf0": oh10_a.ovf0,
                "ovf1": oh10_a.ovf1,
            },
            "oracle_h10_b": {
                "dd": oh10_b.mean_d1 - oh10_b.mean_d0,
                "dv": oh10_b.mean_v1 - oh10_b.mean_v0,
                "ovf0": oh10_b.ovf0,
                "ovf1": oh10_b.ovf1,
            },
            "oracle_h4": {
                "dd": oh4.mean_d1 - oh4.mean_d0,
                "dv": oh4.mean_v1 - oh4.mean_v0,
                "ovf0": oh4.ovf0,
                "ovf1": oh4.ovf1,
            },
            "online": online_map,
        });
        writeln!(writer, "{}", rec).expect("write jsonl");
        if (idx + 1) % 10 == 0 || idx + 1 == decisions.len() {
            writer.flush().expect("flush");
            eprintln!(
                "[audit] {}/{} done (elapsed {:.1}s)",
                idx + 1,
                decisions.len(),
                t_all.elapsed().as_secs_f64()
            );
        }
    }
    writer.flush().expect("final flush");
    eprintln!(
        "Audit complete: wrote {} records to {} in {:.1}s",
        decisions.len(),
        out_path,
        t_all.elapsed().as_secs_f64()
    );
}

//! Offline Close-Move Audit of 2-Step and 3-Step Strong-Policy (V2-Lite) Non-Clairvoyant Lookahead (Neon).
//! Evaluates 4-PPS-feasible V2-Lite lookahead configs on independent CRN futures against a strong
//! strictly non-clairvoyant Eval Oracle (V2L_w8_b64_h8_f16, T=6 steps, K=32 split 16+16).

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::v2lite::{gen_futures_for_decision, CloseDecision, V2LiteConfig, V2LitePool},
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
        let seed = 0x3c9d71a3u64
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
        eprintln!("[collect] game {} done ({}/{})", game_idx, out.len(), target_n);
    }
    out
}

fn main() {
    let target_n: usize = std::env::args()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .unwrap_or(80);
    let out_path = std::env::args()
        .nth(2)
        .unwrap_or_else(|| "research/strong_2step/diag_80.jsonl".to_string());

    if let Some(parent) = Path::new(&out_path).parent() {
        fs::create_dir_all(parent).expect("create_dir_all");
    }

    let t_all = Instant::now();
    let decisions = collect_close_decisions(target_n);
    eprintln!("Collected {} close decisions in {:.1}s", decisions.len(), t_all.elapsed().as_secs_f64());

    let mut pool = V2LitePool::new(4);

    // Strong strictly non-clairvoyant Eval Oracle (196.50 inf-100L, equal to V2 Wide 12!)
    let oracle_cfg = V2LiteConfig {
        name: "oracle_v2l_w8_b64_h8",
        prefix_w: 192,
        worlds: 8,
        width: 64,
        horizon: 8,
        final_n: 16,
    };

    let cfg_fast = V2LiteConfig {
        name: "w4_b32_h7_f12",
        prefix_w: 96,
        worlds: 4,
        width: 32,
        horizon: 7,
        final_n: 12,
    };
    let cfg_med = V2LiteConfig {
        name: "w6_b48_h8_f16",
        prefix_w: 128,
        worlds: 6,
        width: 48,
        horizon: 8,
        final_n: 16,
    };

    let online_configs: Vec<(&str, V2LiteConfig, usize, usize)> = vec![
        ("S1_fast_2step_K24", cfg_fast, 2, 24),
        ("S2_fast_3step_K20", cfg_fast, 3, 20),
        ("S3_med_2step_K16",  cfg_med,  2, 16),
        ("S4_med_3step_K12",  cfg_med,  3, 12),
    ];

    let mut writer = BufWriter::new(File::create(&out_path).expect("create out"));

    for (idx, (seed, lock, dec)) in decisions.iter().enumerate() {
        let eval_seed = 0xE1A1_0000_0000u64 ^ ((idx as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15));
        let online_seed = 0x0A11_0000_0000u64 ^ ((idx as u64 + 1).wrapping_mul(0x517cc1b727220a95));

        let eval_futures = gen_futures_for_decision(dec, 32, 6, eval_seed, true);
        let online_futures = gen_futures_for_decision(dec, 24, 3, online_seed, true);

        let oa = pool.lookahead_pair(dec, &eval_futures[..16], 6, &oracle_cfg);
        let ob = pool.lookahead_pair(dec, &eval_futures[16..32], 6, &oracle_cfg);

        let mut omap = serde_json::Map::new();
        for &(name, cfg, steps, k) in &online_configs {
            let st = pool.lookahead_pair(dec, &online_futures[..k], steps, &cfg);
            omap.insert(
                name.to_string(),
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
            "oracle_a": { "dd": oa.mean_d1 - oa.mean_d0, "dv": oa.mean_v1 - oa.mean_v0, "ovf": oa.ovf0 + oa.ovf1 },
            "oracle_b": { "dd": ob.mean_d1 - ob.mean_d0, "dv": ob.mean_v1 - ob.mean_v0, "ovf": ob.ovf0 + ob.ovf1 },
            "online": omap,
        });
        writeln!(writer, "{}", rec).expect("write");
        if (idx + 1) % 10 == 0 || idx + 1 == decisions.len() {
            writer.flush().expect("flush");
            eprintln!("[audit] {}/{} done (elapsed {:.1}s)", idx + 1, decisions.len(), t_all.elapsed().as_secs_f64());
        }
    }
    writer.flush().expect("final flush");
    eprintln!("Done in {:.1}s", t_all.elapsed().as_secs_f64());
}

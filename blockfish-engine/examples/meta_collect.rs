//! Collect mid-game close decisions (rem > 18, gap < 150 mr) with 22 zero-cost search-tree
//! meta-features from wide_v2_48_net and strong non-clairvoyant Eval Oracle labels
//! (V2L_w8_b64_h8_f16, T=6 + settle_known4, K=24 stratified CRN futures).

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::v2lite::{gen_futures_for_decision, MetaDecision, V2LiteConfig, V2LitePool},
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    convert::TryInto,
    fs::{self, OpenOptions},
    io::{BufWriter, Write},
    path::Path,
    rc::Rc,
    time::Instant,
};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let game_start: u64 = args.get(1).and_then(|s| s.parse().ok()).unwrap_or(0);
    let target_n: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(200);
    let out_path = args
        .get(3)
        .cloned()
        .unwrap_or_else(|| "research/search_meta/meta_400.jsonl".to_string());

    if let Some(parent) = Path::new(&out_path).parent() {
        fs::create_dir_all(parent).expect("create_dir_all");
    }

    let t_all = Instant::now();
    let rules = Rc::new(Ruleset::jstris_180());
    let mut engine = Engine::new(Strategy::WideV2).expect("engine");
    engine.sample(4, 4);
    engine.learn();

    let mut collected: Vec<(u64, u16, MetaDecision)> = Vec::with_capacity(target_n);
    let mut gidx = game_start;
    while collected.len() < target_n {
        let seed = 0x8f1bbcdcu64
            .wrapping_add(gidx.wrapping_mul(0x9e3779b97f4a7c15))
            ^ 0x517cc1b727220a95;
        gidx += 1;
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut remaining: u16 = 100;
        let mut locked: u16 = 0;

        while !st.is_top_out() && remaining > 18 && locked < 400 && collected.len() < target_n {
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
            let decision = engine.decide(&obs, None).expect("decide");
            if let Some(md) = engine.last_meta() {
                collected.push((seed, locked, md));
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
            "[collect] game {} done ({}/{} close decisions, {:.1}s)",
            gidx - 1,
            collected.len(),
            target_n,
            t_all.elapsed().as_secs_f64()
        );
    }

    let mut pool = V2LitePool::new(4);
    let oracle_cfg = V2LiteConfig {
        name: "oracle_v2l_w8_b64_h8",
        prefix_w: 192,
        worlds: 8,
        width: 64,
        horizon: 8,
        final_n: 16,
    };

    let file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&out_path)
        .expect("open out");
    let mut writer = BufWriter::new(file);

    for (i, (seed, lock, md)) in collected.iter().enumerate() {
        let eval_seed = 0xE1A1_0000_0000u64
            ^ seed.wrapping_mul(0x517cc1b727220a95)
            ^ ((*lock as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15));
        let futures = gen_futures_for_decision(&md.cd, 24, 6, eval_seed, true);
        let st = pool.lookahead_pair(&md.cd, &futures, 6, &oracle_cfg);
        let f = &md.feat;
        let rec = json!({
            "seed": seed,
            "lock": lock,
            "rem": md.cd.rem,
            "oracle_dv": st.mean_v1 - st.mean_v0,
            "oracle_dd": st.mean_d1 - st.mean_d0,
            "oracle_ovf": st.ovf0 + st.ovf1,
            "f": {
                "gap_milli": f.gap_milli,
                "d_mean_credit": f.d_mean_credit,
                "d_prefix_bonus": f.d_prefix_bonus,
                "d_clair_uplift": f.d_clair_uplift,
                "d_win_rate": f.d_win_rate,
                "d_zero_rate": f.d_zero_rate,
                "d_std_credit": f.d_std_credit,
                "d_p25_credit": f.d_p25_credit,
                "d_p50_credit": f.d_p50_credit,
                "d_p75_credit": f.d_p75_credit,
                "beat_rate_1_over_0": f.beat_rate_1_over_0,
                "tie_rate": f.tie_rate,
                "d_dug": f.d_dug,
                "d_refills": f.d_refills,
                "d_cap_cells": f.d_cap_cells,
                "d_cap_high": f.d_cap_high,
                "d_hole0_cov": f.d_hole0_cov,
                "d_holes_cov4": f.d_holes_cov4,
                "g_vis": f.g_vis,
                "unseen_x_ddug": f.unseen_x_ddug,
                "bag_cnt": f.bag_cnt,
                "n_close_roots": f.n_close_roots,
            }
        });
        writeln!(writer, "{}", rec).expect("write");
        if (i + 1) % 25 == 0 || i + 1 == collected.len() {
            writer.flush().expect("flush");
            eprintln!(
                "[oracle] {}/{} labeled ({:.1}s)",
                i + 1,
                collected.len(),
                t_all.elapsed().as_secs_f64()
            );
        }
    }
    writer.flush().expect("final flush");
    eprintln!("Batch done: {} records in {:.1}s (next game_start={})", collected.len(), t_all.elapsed().as_secs_f64(), gidx);
}

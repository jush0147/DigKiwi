//! Paired blind 100L benchmark runner for ONCR (Online Non-Clairvoyant Rollout Reranker) vs stock wide_v2_48_net.
//! Supports chunked execution over a frozen seed file.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    convert::TryInto,
    fs::{File, OpenOptions},
    io::{BufRead, BufReader, Write},
    rc::Rc,
    time::Instant,
};

fn run_game(seed: u64, rules: &Rc<Ruleset>, oncr: bool) -> serde_json::Value {
    if oncr {
        std::env::set_var("KITE_ONCR", "1");
    } else {
        std::env::set_var("KITE_ONCR", "0");
    }
    let mut engine = Engine::new(Strategy::WideV2).expect("engine init");
    engine.sample(4, 4);
    engine.learn();

    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut total_us: u64 = 0;
    let mut mid_us: u64 = 0;
    let mut mid_locks: u32 = 0;
    let mut slow_250_all: u32 = 0;
    let mut slow_250_mid: u32 = 0;
    let mut max_mid_us: u64 = 0;
    let mut max_all_us: u64 = 0;

    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        if locked == 500 {
            break "cap500";
        }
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
        let t0 = Instant::now();
        let decision = engine.decide(&obs, None).expect("decide");
        let dt_us = t0.elapsed().as_micros() as u64;
        total_us += dt_us;
        if dt_us > max_all_us {
            max_all_us = dt_us;
        }
        if dt_us > 250_000 {
            slow_250_all += 1;
        }
        if remaining > 12 {
            mid_us += dt_us;
            mid_locks += 1;
            if dt_us > max_mid_us {
                max_mid_us = dt_us;
            }
            if dt_us > 250_000 {
                slow_250_mid += 1;
            }
        }
        match decision {
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                let dug = st.hard_drop().1 as u16;
                remaining = remaining.saturating_sub(dug);
                locked += 1;
            }
            Decision::NoMove => break "no_move",
            Decision::Stop { .. } => break "stop",
        }
    };
    let (triggers, flips) = engine.oncr_stats();
    json!({
        "seed": seed,
        "mode": if oncr { "oncr_r5" } else { "stock" },
        "status": status,
        "pieces": locked,
        "remaining": remaining,
        "mean_ms": (total_us as f64) / (locked.max(1) as f64) / 1000.0,
        "mid_mean_ms": (mid_us as f64) / (mid_locks.max(1) as f64) / 1000.0,
        "mid_locks": mid_locks,
        "slow_250_all": slow_250_all,
        "slow_250_mid": slow_250_mid,
        "max_mid_ms": (max_mid_us as f64) / 1000.0,
        "max_all_ms": (max_all_us as f64) / 1000.0,
        "triggers": triggers,
        "flips": flips,
    })
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 6 {
        eprintln!("Usage: oncr_blind_bench <seeds_file> <start_idx> <count> <stock|oncr|both> <out_jsonl>");
        std::process::exit(2);
    }
    let seeds_file = &args[1];
    let start_idx: usize = args[2].parse().expect("start_idx");
    let count: usize = args[3].parse().expect("count");
    let mode = args[4].as_str();
    let out_path = &args[5];

    let seeds: Vec<u64> = BufReader::new(File::open(seeds_file).expect("open seeds"))
        .lines()
        .filter_map(|l| l.ok())
        .map(|l| l.trim().to_string())
        .filter(|l| !l.is_empty() && !l.starts_with('#'))
        .map(|l| l.parse::<u64>().expect("parse seed"))
        .collect();

    let end_idx = (start_idx + count).min(seeds.len());
    let rules = Rc::new(Ruleset::jstris_180());
    let mut out = OpenOptions::new()
        .create(true)
        .append(true)
        .open(out_path)
        .expect("open out");

    let t_all = Instant::now();
    for idx in start_idx..end_idx {
        let seed = seeds[idx];
        if mode == "stock" || mode == "both" {
            let rec = run_game(seed, &rules, false);
            writeln!(out, "{}", rec).expect("write");
            out.flush().expect("flush");
            eprintln!(
                "[idx={:02}] stock   pieces={} mid_ms={:.1} >250m={} (elapsed {:.1}s)",
                idx,
                rec["pieces"],
                rec["mid_mean_ms"].as_f64().unwrap(),
                rec["slow_250_mid"],
                t_all.elapsed().as_secs_f64()
            );
        }
        if mode == "oncr" || mode == "both" {
            let rec = run_game(seed, &rules, true);
            writeln!(out, "{}", rec).expect("write");
            out.flush().expect("flush");
            eprintln!(
                "[idx={:02}] oncr_r5 pieces={} mid_ms={:.1} >250m={} trig={} flip={} (elapsed {:.1}s)",
                idx,
                rec["pieces"],
                rec["mid_mean_ms"].as_f64().unwrap(),
                rec["slow_250_mid"],
                rec["triggers"],
                rec["flips"],
                t_all.elapsed().as_secs_f64()
            );
        }
    }
}

use blockfish::ai::kite::ReuseMode;
use blockfish::decision::{Decision, Engine, Observation, Strategy};
use serde::Deserialize;
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::time::Instant;

#[derive(Deserialize)]
struct TraceLine {
    observation: Option<Observation>,
    decision: Option<Decision>,
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: wide-reuse-bench <trace1.jsonl> [trace2.jsonl ...]");
        std::process::exit(1);
    }

    let mut games: Vec<Vec<(Observation, Decision)>> = Vec::new();
    for path in &args[1..] {
        let reader = BufReader::new(File::open(path).expect("open trace"));
        let mut turns = Vec::new();
        for line in reader.lines() {
            let line = line.unwrap();
            if line.trim().is_empty() { continue; }
            let tl: TraceLine = serde_json::from_str(&line).unwrap();
            if let (Some(o), Some(d)) = (tl.observation, tl.decision) {
                turns.push((o, d));
            }
        }
        games.push(turns);
    }
    let total_locks: usize = games.iter().map(|g| g.len()).sum();
    println!("Loaded {} games ({} total locks)", games.len(), total_locks);

    let modes = [
        ("None (stock) ", ReuseMode::None),
        ("WorldD1      ", ReuseMode::WorldD1),
        ("SplitD1      ", ReuseMode::SplitD1),
    ];

    let mut baseline_ms = 0.0f64;
    for (name, mode) in modes {
        let mut engine = Engine::new(Strategy::WideV2).unwrap();
        let mut mismatches = 0usize;
        let mut total_us = 0u128;
        let mut sum_pref = 0u64;
        let mut sum_d1 = 0u64;
        let mut sum_d2 = 0u64;
        let mut sum_rest = 0u64;
        let mut sum_d1_hits = 0u64;
        let mut sum_d1_wtot = 0u64;
        let mut sum_d2_hits = 0u64;
        let mut sum_d2_wtot = 0u64;

        for turns in &games {
            engine.set_reuse_mode(mode);
            let t0 = Instant::now();
            for (obs, expected) in turns {
                let got = engine.decide(obs, None).unwrap();
                if got != *expected {
                    mismatches += 1;
                    if mismatches <= 3 {
                        eprintln!("MISMATCH mode={:?} lock={}", mode, obs.locked);
                    }
                }
            }
            total_us += t0.elapsed().as_micros();
            let p = engine.reuse_profile().unwrap();
            sum_pref += p.prefix_us;
            sum_d1 += p.world_d1_us;
            sum_d2 += p.world_d2_us;
            sum_rest += p.world_rest_us;
            sum_d1_hits += p.d1_world_hits;
            sum_d1_wtot += p.d1_world_total;
            sum_d2_hits += p.d2_world_hits;
            sum_d2_wtot += p.d2_world_total;
        }
        let ms_per_game = (total_us as f64 / 1000.0) / games.len() as f64;
        if mode == ReuseMode::None {
            baseline_ms = ms_per_game;
        }
        let delta_pct = (ms_per_game - baseline_ms) / baseline_ms * 100.0;
        let ng = games.len() as f64;
        println!(
            "{} | {:7.1} ms/g ({:+5.1}%) | mis={} | pref={:6.1} d1={:6.1} d2={:6.1} rest={:6.1} | d1_hit={:.1}% d2_hit={:.1}%",
            name,
            ms_per_game,
            delta_pct,
            mismatches,
            (sum_pref as f64 / 1000.0) / ng,
            (sum_d1 as f64 / 1000.0) / ng,
            (sum_d2 as f64 / 1000.0) / ng,
            (sum_rest as f64 / 1000.0) / ng,
            100.0 * sum_d1_hits as f64 / sum_d1_wtot.max(1) as f64,
            100.0 * sum_d2_hits as f64 / sum_d2_wtot.max(1) as f64,
        );
    }
}

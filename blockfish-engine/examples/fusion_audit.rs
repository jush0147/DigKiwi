//! Collect real `wide_v2_48_net` mid-game decisions, compute exact Strategy Fusion decomposition
//! (S_clair = S_rigid + p7_opt + fusion_p7) across 48 worlds, and validate top-2 competing moves
//! with K=32 CRN paired rollouts.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::fusion_audit::{audit_decisions, MoveMetrics, RootDecision},
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    convert::TryInto,
    env,
    fs::{File, OpenOptions},
    io::{BufRead, BufReader, Write},
    time::Instant,
};

#[inline]
fn char_to_idx(c: char) -> u8 {
    match c {
        'I' => 0,
        'O' => 1,
        'T' => 2,
        'S' => 3,
        'Z' => 4,
        'J' => 5,
        'L' => 6,
        _ => panic!("unknown piece"),
    }
}

fn metrics_json(m: &MoveMetrics) -> serde_json::Value {
    json!({
        "wide_total": m.wide_total,
        "s_clair": m.s_clair,
        "s_p7": m.s_p7,
        "s_rigid": m.s_rigid,
        "p7_opt": m.p7_opt,
        "fusion_p7": m.fusion_p7,
        "fusion_all": m.fusion_all,
        "world_std": m.world_std,
        "n_win_prefixes": m.n_win_prefixes,
        "d_first": m.d_first,
    })
}

fn collect_decisions_for_seed(
    seed: u64,
    stride: u16,
) -> Result<Vec<RootDecision>, Box<dyn std::error::Error>> {
    let cfg = Config::jstris_100l(Some(seed));
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = Engine::new(Strategy::WideV2)?;
    engine.sample(4, 4);
    engine.learn();
    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut decisions = Vec::new();

    while !st.is_top_out() && remaining > 0 {
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let g = st.garbage_rows() as usize;
        let obs = Observation {
            current: st.current_piece_type().ok_or("missing active piece")?,
            next: st.next().try_into()?,
            hold: st.held(),
            garbage_rows: g as u16,
            remaining,
            locked,
            rows,
        };

        if locked > 0 && locked % stride == 0 && (25..=85).contains(&remaining) && (7..=9).contains(&g) {
            let top_row = (0..20).rev().find(|&y| rows[y] != 0).map_or(0, |y| y + 1);
            if top_row <= g + 6 {
                let mut cap = 0u64;
                for y in g..top_row {
                    cap |= ((rows[y] as u64) & 1023) << (10 * (y - g));
                }
                let mut holes = [0u8; 9];
                let mut ok = true;
                for d in 0..g {
                    let mask = (!rows[g - 1 - d]) as u64 & 1023;
                    if mask.count_ones() != 1 {
                        ok = false;
                        break;
                    }
                    holes[d] = mask.trailing_zeros() as u8;
                }
                if ok {
                    let mut q = [0u8; 7];
                    let mut n = 0;
                    if let Some(hc) = obs.hold {
                        q[n] = char_to_idx(hc);
                        n += 1;
                    }
                    q[n] = char_to_idx(obs.current);
                    n += 1;
                    for &nc in &obs.next {
                        q[n] = char_to_idx(nc);
                        n += 1;
                    }
                    let bag = obs.bag_mask()?;
                    decisions.push(RootDecision {
                        seed,
                        lock: locked,
                        rem: remaining,
                        cap,
                        q,
                        n,
                        held: obs.hold.is_some(),
                        bag,
                        holes,
                        g,
                    });
                }
            }
        }

        match engine.decide(&obs, None)? {
            Decision::Stop { .. } | Decision::NoMove => break,
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                remaining -= st.hard_drop().1 as u16;
                locked += 1;
            }
        }
    }
    Ok(decisions)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();
    let mut seeds_path = String::new();
    let mut out_path = String::new();
    let mut k_futures: usize = 32;
    let mut stride: u16 = 8;
    let mut max_gap: f64 = 0.50;
    let mut start: usize = 0;
    let mut end: Option<usize> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seeds" => { i += 1; seeds_path = args[i].clone(); }
            "--out" => { i += 1; out_path = args[i].clone(); }
            "--k" => { i += 1; k_futures = args[i].parse()?; }
            "--stride" => { i += 1; stride = args[i].parse()?; }
            "--max-gap" => { i += 1; max_gap = args[i].parse()?; }
            "--start" => { i += 1; start = args[i].parse()?; }
            "--end" => { i += 1; end = Some(args[i].parse()?); }
            other => return Err(format!("unknown arg: {other}").into()),
        }
        i += 1;
    }

    let reader = BufReader::new(File::open(&seeds_path)?);
    let all_seeds: Vec<u64> = reader
        .lines()
        .filter_map(|l| l.ok())
        .map(|l| l.trim().to_string())
        .filter(|l| !l.is_empty())
        .map(|l| l.parse::<u64>().unwrap())
        .collect();
    let stop = end.unwrap_or(all_seeds.len()).min(all_seeds.len());
    let mut out = OpenOptions::new().create(true).append(true).open(&out_path)?;

    let t_total = Instant::now();
    for (idx, &seed) in all_seeds[start..stop].iter().enumerate() {
        let t0 = Instant::now();
        let decisions = collect_decisions_for_seed(seed, stride)?;
        let t_play = t0.elapsed().as_secs_f64();
        let t1 = Instant::now();
        let results = audit_decisions(&decisions, k_futures, max_gap, 4);
        let t_eval = t1.elapsed().as_secs_f64();
        for r in &results {
            let line = json!({
                "seed": r.seed.to_string(),
                "lock": r.lock,
                "rem": r.rem,
                "m0": metrics_json(&r.m0),
                "m1": metrics_json(&r.m1),
                "y16_m0": r.y16_m0,
                "y24_m0": r.y24_m0,
                "y16_m1": r.y16_m1,
                "y24_m1": r.y24_m1,
                "dead_m0": r.dead_m0,
                "dead_m1": r.dead_m1,
            });
            writeln!(out, "{line}")?;
        }
        out.flush()?;
        eprintln!(
            "[{:2}/{}] seed={} dec={} close={} play={:.1}s eval={:.1}s dead={}/{}",
            start + idx + 1,
            stop,
            seed,
            decisions.len(),
            results.len(),
            t_play,
            t_eval,
            results.iter().map(|r| r.dead_m0).sum::<u32>(),
            results.iter().map(|r| r.dead_m1).sum::<u32>(),
        );
    }
    eprintln!("Done batch {start}..{stop} in {:.1}s", t_total.elapsed().as_secs_f64());
    Ok(())
}

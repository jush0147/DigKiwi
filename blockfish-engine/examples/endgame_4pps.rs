//! Exact-equivalence paired endgame 4-PPS benchmark for `wide_v2_48_net` (`rem <= 12`).
//! Plays stock `wide_v2_48_net` ONCE per seed up to `remaining <= 12` (recording mid-game
//! latency and >250ms count), clones `Stacker`, and runs each endgame arm from that exact state.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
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

struct ArmSpec {
    name: &'static str,
    eg_w: Option<&'static str>,
    eg_worlds: Option<&'static str>,
    eg_horizon: Option<&'static str>,
    adapt_first: Option<&'static str>,
    adapt_gap: Option<&'static str>,
}

fn step_obs(st: &Stacker, remaining: u16, locked: u16) -> Result<Observation, Box<dyn std::error::Error>> {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Ok(Observation {
        current: st.current_piece_type().ok_or("missing active piece")?,
        next: st.next().try_into()?,
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining,
        locked,
        rows,
    })
}

fn set_opt(key: &str, val: Option<&str>) {
    match val {
        Some(v) => env::set_var(key, v),
        None => env::remove_var(key),
    }
}

fn finish_endgame(
    mut st: Stacker,
    mut remaining: u16,
    pre_locks: u16,
    arm: &ArmSpec,
) -> Result<(u16, String, u64, u64, u32), Box<dyn std::error::Error>> {
    set_opt("KITE_EG_W", arm.eg_w);
    set_opt("KITE_EG_WORLDS", arm.eg_worlds);
    set_opt("KITE_EG_HORIZON", arm.eg_horizon);
    set_opt("KITE_EG_ADAPT_FIRST", arm.adapt_first);
    set_opt("KITE_EG_ADAPT_GAP", arm.adapt_gap);

    let mut engine = Engine::new(Strategy::WideV2)?;
    engine.sample(4, 4);
    engine.learn();
    let mut locked = pre_locks;
    let mut sum_us: u64 = 0;
    let mut max_us: u64 = 0;
    let mut gt250: u32 = 0;

    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        let obs = step_obs(&st, remaining, locked)?;
        let t0 = Instant::now();
        let dec = engine.decide(&obs, None)?;
        let us = t0.elapsed().as_micros() as u64;
        sum_us += us;
        if us > max_us {
            max_us = us;
        }
        if us > 250_000 {
            gt250 += 1;
        }
        match dec {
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
    Ok((locked - pre_locks, status.to_string(), sum_us, max_us, gt250))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();
    let mut seeds_path = String::new();
    let mut out_path = String::new();
    let mut preset = "calibrate".to_string();
    let mut start: usize = 0;
    let mut end: Option<usize> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seeds" => { i += 1; seeds_path = args[i].clone(); }
            "--out" => { i += 1; out_path = args[i].clone(); }
            "--preset" => { i += 1; preset = args[i].clone(); }
            "--start" => { i += 1; start = args[i].parse()?; }
            "--end" => { i += 1; end = Some(args[i].parse()?); }
            other => return Err(format!("unknown arg: {other}").into()),
        }
        i += 1;
    }

    let arms: Vec<ArmSpec> = if preset == "calibrate" {
        vec![
            ArmSpec { name: "base", eg_w: None, eg_worlds: None, eg_horizon: None, adapt_first: None, adapt_gap: None },
            ArmSpec { name: "eg_w48_h10", eg_w: Some("768"), eg_worlds: Some("48"), eg_horizon: Some("10"), adapt_first: None, adapt_gap: None },
            ArmSpec { name: "eg_w48_h12", eg_w: Some("768"), eg_worlds: Some("48"), eg_horizon: Some("12"), adapt_first: None, adapt_gap: None },
            ArmSpec { name: "eg_adapt_48", eg_w: Some("768"), eg_worlds: None, eg_horizon: Some("12"), adapt_first: Some("48"), adapt_gap: Some("150") },
            ArmSpec { name: "eg_adapt_32", eg_w: Some("768"), eg_worlds: None, eg_horizon: Some("12"), adapt_first: Some("32"), adapt_gap: Some("150") },
        ]
    } else if preset == "blind" {
        vec![
            ArmSpec { name: "base", eg_w: None, eg_worlds: None, eg_horizon: None, adapt_first: None, adapt_gap: None },
            ArmSpec { name: "eg_w48_h12", eg_w: Some("768"), eg_worlds: Some("48"), eg_horizon: Some("12"), adapt_first: None, adapt_gap: None },
            ArmSpec { name: "eg_adapt_32", eg_w: Some("768"), eg_worlds: None, eg_horizon: Some("12"), adapt_first: Some("32"), adapt_gap: Some("150") },
        ]
    } else {
        return Err(format!("unknown preset: {preset}").into());
    };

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
        set_opt("KITE_EG_W", None);
        set_opt("KITE_EG_WORLDS", None);
        set_opt("KITE_EG_HORIZON", None);
        set_opt("KITE_EG_ADAPT_FIRST", None);
        set_opt("KITE_EG_ADAPT_GAP", None);

        let cfg = Config::jstris_100l(Some(seed));
        let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let mut engine = Engine::new(Strategy::WideV2)?;
        engine.sample(4, 4);
        engine.learn();
        let mut remaining: u16 = 100;
        let mut locked: u16 = 0;
        let mut mid_sum_us: u64 = 0;
        let mut mid_gt250: u32 = 0;

        while !st.is_top_out() && remaining > 12 {
            let obs = step_obs(&st, remaining, locked)?;
            let t0 = Instant::now();
            let dec = engine.decide(&obs, None)?;
            let us = t0.elapsed().as_micros() as u64;
            mid_sum_us += us;
            if us > 250_000 {
                mid_gt250 += 1;
            }
            match dec {
                Decision::Stop { .. } | Decision::NoMove => break,
                Decision::Play { mut inputs, .. } => {
                    assert_eq!(inputs.pop(), Some(Input::HD));
                    st.run(inputs);
                    remaining -= st.hard_drop().1 as u16;
                    locked += 1;
                }
            }
        }

        let mut arm_res = serde_json::Map::new();
        let mut log_str = String::new();
        let mut base_eg = 0i32;
        for arm in &arms {
            let (eg_locks, status, eg_sum_us, eg_max_us, eg_gt250) =
                finish_endgame(st.clone(), remaining, locked, arm)?;
            if arm.name == "base" {
                base_eg = eg_locks as i32;
            }
            let diff = eg_locks as i32 - base_eg;
            let eg_ms = eg_sum_us as f64 / eg_locks.max(1) as f64 / 1000.0;
            log_str.push_str(&format!(" {}={}({:+}|{:.0}ms|>{})", arm.name, eg_locks, diff, eg_ms, eg_gt250));
            arm_res.insert(
                arm.name.to_string(),
                json!({
                    "eg_pieces": eg_locks,
                    "total_pieces": locked + eg_locks,
                    "status": status,
                    "eg_sum_us": eg_sum_us,
                    "eg_max_us": eg_max_us,
                    "eg_gt250": eg_gt250,
                }),
            );
        }
        let line = json!({
            "seed": seed.to_string(),
            "pre_locks": locked,
            "pre_rem": remaining,
            "mid_sum_us": mid_sum_us,
            "mid_gt250": mid_gt250,
            "arms": arm_res,
        });
        writeln!(out, "{line}")?;
        out.flush()?;
        eprintln!("[{:2}/{}] seed={} pre={} mid_>250={} {}", start + idx + 1, stop, seed, locked, mid_gt250, log_str);
    }
    eprintln!("Done batch {start}..{stop} in {:.1}s", t_total.elapsed().as_secs_f64());
    Ok(())
}

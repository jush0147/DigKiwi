//! Fast exact-equivalence paired endgame benchmark for `wide_v2_48_net` (`rem <= 12`).
//! Plays stock `wide_v2_48_net` ONCE per seed up to the first lock with `remaining <= 12`,
//! clones `Stacker`, and runs each endgame arm from that exact identical state.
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
    name: String,
    mode: Option<String>,
    extra: Option<String>,
    step: Option<String>,
    horizon: Option<String>,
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

fn finish_endgame(
    mut st: Stacker,
    mut remaining: u16,
    pre_locks: u16,
    arm: &ArmSpec,
) -> Result<(u16, String, f64, f64, u32), Box<dyn std::error::Error>> {
    match &arm.mode {
        Some(v) => env::set_var("KITE_EG_MODE", v),
        None => env::remove_var("KITE_EG_MODE"),
    }
    match &arm.extra {
        Some(v) => env::set_var("KITE_EG_EXTRA", v),
        None => env::remove_var("KITE_EG_EXTRA"),
    }
    match &arm.step {
        Some(v) => env::set_var("KITE_EG_STEP", v),
        None => env::remove_var("KITE_EG_STEP"),
    }
    match &arm.horizon {
        Some(v) => env::set_var("KITE_EG_HORIZON", v),
        None => env::remove_var("KITE_EG_HORIZON"),
    }

    let mut engine = Engine::new(Strategy::WideV2)?;
    engine.sample(4, 4);
    engine.learn();
    let mut locked = pre_locks;
    let mut us_list: Vec<u64> = Vec::with_capacity(32);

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
        us_list.push(t0.elapsed().as_micros() as u64);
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

    let eg_locks = locked - pre_locks;
    let mean_ms = if us_list.is_empty() {
        0.0
    } else {
        us_list.iter().sum::<u64>() as f64 / us_list.len() as f64 / 1000.0
    };
    let max_ms = us_list.iter().copied().max().unwrap_or(0) as f64 / 1000.0;
    let gt250 = us_list.iter().filter(|&&u| u > 250_000).count() as u32;
    Ok((eg_locks, status.to_string(), mean_ms, max_ms, gt250))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();
    let mut seeds_path = String::new();
    let mut out_path = String::new();
    let mut mode_preset = "calibrate".to_string();
    let mut start: usize = 0;
    let mut end: Option<usize> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seeds" => { i += 1; seeds_path = args[i].clone(); }
            "--out" => { i += 1; out_path = args[i].clone(); }
            "--preset" => { i += 1; mode_preset = args[i].clone(); }
            "--start" => { i += 1; start = args[i].parse()?; }
            "--end" => { i += 1; end = Some(args[i].parse()?); }
            other => return Err(format!("unknown arg: {other}").into()),
        }
        i += 1;
    }

    let arms: Vec<ArmSpec> = if mode_preset == "calibrate" {
        vec![
            ArmSpec { name: "base".into(), mode: None, extra: None, step: None, horizon: None },
            ArmSpec { name: "eg_h12_s500".into(), mode: Some("exact_depth".into()), extra: Some("2".into()), step: Some("500".into()), horizon: Some("12".into()) },
            ArmSpec { name: "eg_h12_s350".into(), mode: Some("exact_depth".into()), extra: Some("3".into()), step: Some("350".into()), horizon: Some("12".into()) },
            ArmSpec { name: "eg_h14_s350".into(), mode: Some("exact_depth".into()), extra: Some("3".into()), step: Some("350".into()), horizon: Some("14".into()) },
        ]
    } else if mode_preset == "blind_ablate" {
        vec![
            ArmSpec { name: "base".into(), mode: None, extra: None, step: None, horizon: None },
            ArmSpec { name: "eg_h14_stock".into(), mode: None, extra: None, step: None, horizon: Some("14".into()) },
            ArmSpec { name: "eg_h14_exact".into(), mode: Some("exact_depth".into()), extra: Some("3".into()), step: Some("350".into()), horizon: Some("14".into()) },
        ]
    } else if mode_preset == "blind_h14" {
        vec![
            ArmSpec { name: "base".into(), mode: None, extra: None, step: None, horizon: None },
            ArmSpec { name: "eg_h14_s350".into(), mode: Some("exact_depth".into()), extra: Some("3".into()), step: Some("350".into()), horizon: Some("14".into()) },
        ]
    } else if mode_preset == "blind_h12" {
        vec![
            ArmSpec { name: "base".into(), mode: None, extra: None, step: None, horizon: None },
            ArmSpec { name: "eg_h12_s350".into(), mode: Some("exact_depth".into()), extra: Some("3".into()), step: Some("350".into()), horizon: Some("12".into()) },
        ]
    } else {
        return Err(format!("unknown preset: {mode_preset}").into());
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
        env::remove_var("KITE_EG_MODE");
        let cfg = Config::jstris_100l(Some(seed));
        let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let mut engine = Engine::new(Strategy::WideV2)?;
        engine.sample(4, 4);
        engine.learn();
        let mut remaining: u16 = 100;
        let mut locked: u16 = 0;

        while !st.is_top_out() && remaining > 12 {
            let obs = step_obs(&st, remaining, locked)?;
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

        let mut arm_res = serde_json::Map::new();
        let mut log_str = String::new();
        let mut base_eg = 0i32;
        for arm in &arms {
            let (eg_locks, status, mean_ms, max_ms, gt250) =
                finish_endgame(st.clone(), remaining, locked, arm)?;
            if arm.name == "base" {
                base_eg = eg_locks as i32;
            }
            let diff = eg_locks as i32 - base_eg;
            log_str.push_str(&format!(" {}={}({:+}|{:.0}ms)", arm.name, eg_locks, diff, mean_ms));
            arm_res.insert(
                arm.name.clone(),
                json!({
                    "eg_pieces": eg_locks,
                    "total_pieces": locked + eg_locks,
                    "status": status,
                    "eg_mean_ms": (mean_ms * 100.0).round() / 100.0,
                    "eg_max_ms": (max_ms * 100.0).round() / 100.0,
                    "eg_gt250": gt250,
                }),
            );
        }
        let line = json!({
            "seed": seed.to_string(),
            "pre_locks": locked,
            "pre_rem": remaining,
            "arms": arm_res,
        });
        writeln!(out, "{line}")?;
        out.flush()?;
        eprintln!("[{:2}/{}] seed={} pre={}({}) {}", start + idx + 1, stop, seed, locked, remaining, log_str);
    }
    eprintln!("Done batch {start}..{stop} in {:.1}s", t_total.elapsed().as_secs_f64());
    Ok(())
}

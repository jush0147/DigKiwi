//! Offline theoretical information-horizon probe (Neon, #111 Conjecture #2).
//! NON-DEPLOYABLE: Oracle arms inject true future pieces/holes strictly to decompose
//! the information-horizon cost of Next-5 and 9/3 garbage refill under fixed wide_v2 search.
use block_stacker::{offline_oracle_streams_jstris_100l, Config, Ruleset, Stacker};
use blockfish::{
    decision::{Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{convert::TryInto, env, time::Instant};

fn piece_idx(c: char) -> u8 {
    match c {
        'I' => 0,
        'O' => 1,
        'T' => 2,
        'S' => 3,
        'Z' => 4,
        'J' => 5,
        'L' => 6,
        _ => panic!("unknown piece {}", c),
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args().skip(1);
    let mut seed: Option<u64> = None;
    let mut arm = String::from("legal");
    let mut samples: usize = 1;
    let mut threads: usize = 1;
    let mut no_collapse = false;
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--seed" => seed = Some(args.next().ok_or("missing --seed")?.parse()?),
            "--arm" => arm = args.next().ok_or("missing --arm")?,
            "--samples" => samples = args.next().ok_or("missing --samples")?.parse()?,
            "--threads" => threads = args.next().ok_or("missing --threads")?.parse()?,
            "--no-collapse" => no_collapse = true,
            _ => return Err(format!("unknown arg: {}", arg).into()),
        }
    }
    let seed = seed.ok_or("--seed is required")?;
    let (use_oracle_pieces, oracle_hole_limit, extra_suffix, zero_prior): (
        bool,
        Option<usize>,
        usize,
        bool,
    ) = match arm.as_str() {
        "legal" => (false, None, 0, false),
        "hole9" => (false, Some(9), 0, false),
        "hole_inf" => (false, Some(20), 0, false),
        "piece" => (true, None, 0, false),
        "both" => (true, Some(20), 0, false),
        "both_p0" => (true, Some(20), 0, true),
        "both_s6" => (true, Some(24), 6, false),
        "both_s6_p0" => (true, Some(24), 6, true),
        _ => return Err(format!("invalid --arm: {}", arm).into()),
    };

    let (true_pieces, true_holes) = offline_oracle_streams_jstris_100l(seed, 512, 100);
    let cfg = Config::jstris_100l(Some(seed));
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = Engine::new(Strategy::WideV2)?;
    engine.sample(samples, threads);

    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut sum_g: u64 = 0;
    let mut g_le_4: u64 = 0;
    let mut pcs_early: u16 = 0;
    let mut pcs_mid: u16 = 0;
    let mut pcs_end: u16 = 0;
    let t0 = Instant::now();

    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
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

        // Strict alignment assertions on EVERY lock so oracle indexing bugs are impossible.
        let cleared = (100 - remaining) as usize;
        for d in 0..g {
            let visible_mask = (!rows[g - 1 - d]) & 0x3FF;
            let expected_mask = 1u16 << true_holes[cleared + d];
            assert_eq!(
                visible_mask, expected_mask,
                "hole mismatch at lock={} d={} cleared={}",
                locked, d, cleared
            );
        }
        let next_base = locked as usize + if obs.hold.is_some() { 2 } else { 1 };
        for k in 0..5 {
            assert_eq!(
                obs.next[k],
                true_pieces[next_base + k],
                "piece mismatch at lock={} k={}",
                locked,
                k
            );
        }

        let op = if use_oracle_pieces {
            let mut tp = [0u8; 16];
            for j in 0..16 {
                let idx = locked as usize + j;
                tp[j] = if idx < true_pieces.len() {
                    piece_idx(true_pieces[idx])
                } else {
                    0
                };
            }
            Some(tp)
        } else {
            None
        };
        let oh = oracle_hole_limit.map(|lim| {
            let mut th = [0u64; 24];
            for d in 0..24 {
                if cleared + d < 100 {
                    th[d] = 1u64 << true_holes[cleared + d];
                }
            }
            (th, lim)
        });
        engine.set_oracle_for_offline_study(op, oh, !no_collapse, extra_suffix, zero_prior);

        sum_g += g as u64;
        if g <= 4 {
            g_le_4 += 1;
        }
        if remaining > 50 {
            pcs_early += 1;
        } else if remaining > 12 {
            pcs_mid += 1;
        } else {
            pcs_end += 1;
        }

        match engine.decide(&obs, None)? {
            blockfish::decision::Decision::Stop { .. } => break "stop",
            blockfish::decision::Decision::NoMove => break "no_move",
            blockfish::decision::Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                remaining -= st.hard_drop().1 as u16;
                locked += 1;
            }
        }
    };

    let wall_ms = t0.elapsed().as_millis() as u64;
    let locks_f = locked.max(1) as f64;
    println!(
        "{}",
        json!({
            "seed": seed.to_string(),
            "arm": arm,
            "samples": samples,
            "status": status,
            "pieces": locked,
            "cleared": 100 - remaining,
            "mean_g": (sum_g as f64 / locks_f * 1000.0).round() / 1000.0,
            "pct_g_le_4": (g_le_4 as f64 / locks_f * 10000.0).round() / 100.0,
            "pcs_early": pcs_early,
            "pcs_mid": pcs_mid,
            "pcs_end": pcs_end,
            "wall_ms": wall_ms,
        })
    );
    Ok(())
}

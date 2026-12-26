//! Collect real `wide_v2_48_net` mid-game boards and run exact paired H4/H9 rollouts
//! for 3-way orthogonal Bayes-bias vs irreducible-variance vs hole-5..9 decomposition.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::eval_decomp::{calibrate_policy, evaluate_boards, BoardState},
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

fn collect_boards_for_seed(seed: u64, stride: u16) -> Result<Vec<BoardState>, Box<dyn std::error::Error>> {
    let cfg = Config::jstris_100l(Some(seed));
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = Engine::new(Strategy::WideV2)?;
    engine.sample(4, 4);
    engine.learn();
    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut boards = Vec::new();

    while !st.is_top_out() && remaining > 0 {
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let g = st.garbage_rows() as u16;
        let obs = Observation {
            current: st.current_piece_type().ok_or("missing active piece")?,
            next: st.next().try_into()?,
            hold: st.held(),
            garbage_rows: g,
            remaining,
            locked,
            rows,
        };

        if locked > 0 && locked % stride == 0 && (25..=85).contains(&remaining) && g == 9 {
            if let Some(hold_color) = obs.hold {
                let top_row = (0..20).rev().find(|&y| rows[y] != 0).map_or(0, |y| y + 1);
                if top_row <= (g as usize) + 6 {
                    let mut cap = 0u64;
                    for y in (g as usize)..top_row {
                        cap |= ((rows[y] as u64) & 1023) << (10 * (y - g as usize));
                    }
                    let mut holes = [0u8; 9];
                    let mut ok = true;
                    for d in 0..9 {
                        let mask = (!rows[8 - d]) as u64 & 1023;
                        if mask.count_ones() != 1 {
                            ok = false;
                            break;
                        }
                        holes[d] = mask.trailing_zeros() as u8;
                    }
                    if ok {
                        let bag = obs.bag_mask()?;
                        let hand: u8 = match hold_color {
                            'I' => 0, 'O' => 1, 'T' => 2, 'S' => 3, 'Z' => 4, 'J' => 5, 'L' => 6,
                            _ => unreachable!("unknown piece {hold_color}"),
                        };
                        boards.push(BoardState {
                            seed,
                            lock: locked,
                            rem: remaining,
                            cap,
                            hand,
                            bag,
                            holes,
                        });
                    }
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
    Ok(boards)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();
    if args.len() >= 3 && args[1] == "--calibrate" {
        let games: usize = args[2].parse()?;
        let t0 = Instant::now();
        let (avg, dead) = calibrate_policy(games, 4);
        println!(
            "calibrate_policy(games={games}): avg_pieces_100L={avg:.2}, dead={dead}, wall={:.2}s",
            t0.elapsed().as_secs_f64()
        );
        return Ok(());
    }

    let mut seeds_path = String::new();
    let mut out_path = String::new();
    let mut k_futures: usize = 32;
    let mut stride: u16 = 8;
    let mut start: usize = 0;
    let mut end: Option<usize> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seeds" => { i += 1; seeds_path = args[i].clone(); }
            "--out" => { i += 1; out_path = args[i].clone(); }
            "--k" => { i += 1; k_futures = args[i].parse()?; }
            "--stride" => { i += 1; stride = args[i].parse()?; }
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
        let boards = collect_boards_for_seed(seed, stride)?;
        let t_play = t0.elapsed().as_secs_f64();
        let t1 = Instant::now();
        let results = evaluate_boards(&boards, k_futures, 4);
        let t_eval = t1.elapsed().as_secs_f64();
        for r in &results {
            let line = json!({
                "seed": r.state.seed.to_string(),
                "lock": r.state.lock,
                "rem": r.state.rem,
                "cap": r.state.cap,
                "hand": r.state.hand,
                "bag": r.state.bag,
                "holes": r.state.holes,
                "c_flux": r.c_flux,
                "c_leaf": r.c_leaf,
                "c_net": r.c_net,
                "h4_d16": r.h4_d16,
                "h4_d24": r.h4_d24,
                "h4_d32": r.h4_d32,
                "h9_d16": r.h9_d16,
                "h9_d24": r.h9_d24,
                "h9_d32": r.h9_d32,
                "h4_dead": r.h4_dead,
                "h9_dead": r.h9_dead,
            });
            writeln!(out, "{line}")?;
        }
        out.flush()?;
        eprintln!(
            "[{:2}/{}] seed={} boards={} play={:.1}s eval={:.1}s dead={}/{}",
            start + idx + 1,
            stop,
            seed,
            results.len(),
            t_play,
            t_eval,
            results.iter().map(|r| r.h4_dead).sum::<u32>(),
            results.iter().map(|r| r.h9_dead).sum::<u32>(),
        );
    }
    eprintln!("Done batch {start}..{stop} in {:.1}s", t_total.elapsed().as_secs_f64());
    Ok(())
}

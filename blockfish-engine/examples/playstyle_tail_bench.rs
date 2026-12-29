use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::idx_to_color, kite::Playstyle},
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::rc::Rc;
use std::time::Instant;

fn make_obs(st: &Stacker, total_lines: u16, dug: u16, locked: u16) -> (Observation, usize, usize) {
    let mut rows = [0u16; 20];
    let mut top_y = 0usize;
    let g = st.garbage_rows();
    let mut cap_cells = 0usize;
    for ((y, x), _) in st.matrix() {
        let yi = y as usize;
        if yi < 20 {
            rows[yi] |= 1u16 << (x as u16);
            if yi + 1 > top_y {
                top_y = yi + 1;
            }
            if yi >= g {
                cap_cells += 1;
            }
        }
    }
    let snap = st.snapshot().expect("snapshot");
    let cur = snap.queue[0].as_char();
    let hold = snap.hold.map(|c| c.as_char());
    let next = [
        snap.queue[1].as_char(),
        snap.queue[2].as_char(),
        snap.queue[3].as_char(),
        snap.queue[4].as_char(),
        snap.queue[5].as_char(),
    ];
    let obs = Observation {
        rows,
        current: cur,
        hold,
        next,
        garbage_rows: g as u16,
        remaining: total_lines - dug,
        locked,
    };
    let cap_h = top_y.saturating_sub(g);
    (obs, cap_cells, cap_h)
}

fn apply_inputs(st: &mut Stacker, inputs: &[Input]) -> (usize, usize) {
    for &inp in inputs {
        match inp {
            Input::Left => {
                st.move_horizontal(-1);
            }
            Input::Right => {
                st.move_horizontal(1);
            }
            Input::CW => {
                st.rotate(1);
            }
            Input::CCW => {
                st.rotate(-1);
            }
            Input::Rot180 => {
                st.rotate(2);
            }
            Input::SD => {
                st.sonic_drop();
            }
            Input::Hold => {
                st.hold();
            }
            Input::HD => {
                return st.hard_drop();
            }
        }
    }
    (0, 0)
}

fn run_verify() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut eng = Engine::new(Strategy::WideV2).expect("engine");
    eng.sample(4, 1);
    eng.learn();
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(7846402816084111374)));
    let mut dug = 0u16;
    let mut locks = 0u16;
    while dug < 100 && !st.is_top_out() {
        let (obs, _, _) = make_obs(&st, 100, dug, locks);
        match eng.decide(&obs, None).expect("decide") {
            Decision::Play { inputs, .. } => {
                let (_, ds) = apply_inputs(&mut st, &inputs);
                dug += ds as u16;
                locks += 1;
            }
            _ => panic!("unexpected non-play during verify"),
        }
    }
    println!(
        "VERIFY shipped(7846402816084111374) = {} locks, dug={}, top_out={}",
        locks,
        dug,
        st.is_top_out()
    );
    assert_eq!(locks, 184, "shipped parity check failed");
    assert_eq!(dug, 100);
    assert!(!st.is_top_out());
}

fn playstyle_for_arm(arm: &str) -> Playstyle {
    match arm {
        "shipped" => Playstyle::default(),
        "clean_cap" => Playstyle {
            cell_bias_milli: 40,
            ..Default::default()
        },
        "greedy_dig" => Playstyle {
            dig_bias_milli: -150,
            ..Default::default()
        },
        "lse_167" => Playstyle {
            lse_theta: 1.67,
            ..Default::default()
        },
        "refill_info" => Playstyle {
            refill_info_milli: 250,
            ..Default::default()
        },
        other => panic!("unknown arm: {}", other),
    }
}

fn build_arm(arm: &str, threads: usize) -> Engine {
    let mut eng = Engine::new(Strategy::WideV2).expect("engine");
    eng.sample(4, threads);
    eng.learn();
    eng.set_playstyle(playstyle_for_arm(arm));
    eng
}

fn run_full100l(seed_file: &str, arms: &[&str], threads: usize, out_path: &str) {
    let file = File::open(seed_file).expect("open seed file");
    let mut seeds = Vec::new();
    for line in BufReader::new(file).lines() {
        let line = line.expect("read line");
        let t = line.trim();
        if t.is_empty() || t.starts_with('#') {
            continue;
        }
        seeds.push(t.split_whitespace().next().unwrap().parse::<u64>().unwrap());
    }

    let mut out = BufWriter::new(File::create(out_path).expect("create out"));
    writeln!(
        out,
        "game_idx,seed,arm,locks,dug,top_out,mean_cap_cells,mean_cap_h,mean_g,frac_g_le_3,locks_d25,locks_d50,locks_d75,total_ms"
    )
    .unwrap();

    let rules = Rc::new(Ruleset::jstris_180());
    let mut engines: Vec<Engine> = arms.iter().map(|&a| build_arm(a, threads)).collect();
    let t0_all = Instant::now();

    for (gi, &seed) in seeds.iter().enumerate() {
        for (ai, &arm) in arms.iter().enumerate() {
            let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
            let mut dug = 0u16;
            let mut locks = 0u16;
            let mut sum_cells = 0u64;
            let mut sum_h = 0u64;
            let mut sum_g = 0u64;
            let mut cnt_g3 = 0u64;
            let mut l25 = 0u16;
            let mut l50 = 0u16;
            let mut l75 = 0u16;
            let t0 = Instant::now();

            while dug < 100 && !st.is_top_out() && locks < 500 {
                let (obs, cap_cells, cap_h) = make_obs(&st, 100, dug, locks);
                sum_cells += cap_cells as u64;
                sum_h += cap_h as u64;
                sum_g += obs.garbage_rows as u64;
                if obs.garbage_rows <= 3 {
                    cnt_g3 += 1;
                }
                match engines[ai].decide(&obs, None).expect("decide") {
                    Decision::Play { inputs, .. } => {
                        let (_, ds) = apply_inputs(&mut st, &inputs);
                        dug += ds as u16;
                        locks += 1;
                        if l25 == 0 && dug >= 25 {
                            l25 = locks;
                        }
                        if l50 == 0 && dug >= 50 {
                            l50 = locks;
                        }
                        if l75 == 0 && dug >= 75 {
                            l75 = locks;
                        }
                    }
                    _ => break,
                }
            }
            let ms = t0.elapsed().as_secs_f64() * 1000.0;
            let n = locks.max(1) as f64;
            writeln!(
                out,
                "{},{},{},{},{},{},{:.3},{:.3},{:.3},{:.4},{},{},{},{:.1}",
                gi,
                seed,
                arm,
                locks,
                dug,
                u8::from(st.is_top_out() || dug < 100),
                sum_cells as f64 / n,
                sum_h as f64 / n,
                sum_g as f64 / n,
                cnt_g3 as f64 / n,
                l25,
                l50,
                l75,
                ms
            )
            .unwrap();
        }
        out.flush().unwrap();
        if (gi + 1) % 4 == 0 || gi + 1 == seeds.len() {
            eprintln!(
                "Completed {}/{} games ({:.1}s elapsed)",
                gi + 1,
                seeds.len(),
                t0_all.elapsed().as_secs_f64()
            );
        }
    }
}

fn splitmix64(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = x;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

fn run_allmoves(seed_file: &str, futures: usize, threads: usize, out_path: &str) {
    let file = File::open(seed_file).expect("open seed file");
    let mut seeds = Vec::new();
    for line in BufReader::new(file).lines() {
        let line = line.expect("read line");
        let t = line.trim();
        if t.is_empty() || t.starts_with('#') {
            continue;
        }
        seeds.push(t.split_whitespace().next().unwrap().parse::<u64>().unwrap());
    }

    let mut out = BufWriter::new(File::create(out_path).expect("create out"));
    writeln!(out, "board_idx,seed,rank,gap_rows,future_idx,progress").unwrap();

    let rules = Rc::new(Ruleset::jstris_180());
    let mut driver = Engine::new(Strategy::WideV2).expect("driver");
    driver.sample(4, threads);
    driver.learn();

    // Fast non-clairvoyant 4-step follower (12w, narrow 128/44, exact #285/#332 follower spec)
    let mut follower = Engine::new(Strategy::WideV2).expect("follower");
    follower.sample(1, threads);
    follower.learn();
    follower.set_narrow(Some((128, 44)));

    let t0_all = Instant::now();
    for (bi, &seed) in seeds.iter().enumerate() {
        // Play official 100L until rem == 50 (steady-state mid-game)
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let mut dug = 0u16;
        let mut locks = 0u16;
        while dug < 50 && !st.is_top_out() {
            let (obs, _, _) = make_obs(&st, 100, dug, locks);
            match driver.decide(&obs, None).expect("decide") {
                Decision::Play { inputs, .. } => {
                    let (_, ds) = apply_inputs(&mut st, &inputs);
                    dug += ds as u16;
                    locks += 1;
                }
                _ => break,
            }
        }
        if st.is_top_out() || dug < 50 || dug >= 80 {
            continue;
        }
        let (obs0, _, _) = make_obs(&st, 100, dug, locks);
        let Ok(mask0) = obs0.bag_mask() else { continue };
        if obs0.hold.is_none() {
            continue;
        }
        // Run V2 Wide 48 Net once to populate ranked list of ALL legal first moves
        let _ = driver.decide(&obs0, None).expect("decide root");
        let Some(ranked) = driver.last_ranked_places(&obs0) else {
            continue;
        };
        if ranked.len() < 2 {
            continue;
        }
        let residual: Vec<char> = (0..7)
            .filter(|&i| (mask0 & (1u8 << i)) != 0)
            .map(|i| idx_to_color(i).as_char())
            .collect();

        // Pre-clone M CRN futures
        let mut fut_states = Vec::with_capacity(futures);
        for fi in 0..futures {
            let p_seed = splitmix64(seed ^ ((fi as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15)));
            let h_seed = splitmix64(seed ^ ((fi as u64 + 1001).wrapping_mul(0xbf58476d1ce4e5b9)));
            let mut fst = st.clone();
            fst.resample_unseen(p_seed, h_seed, residual.clone());
            fut_states.push(fst);
        }

        // Evaluate EVERY legal first move (all ranks 0..ranked.len()) on all M CRN futures
        for (rank, (inputs0, gap_rows)) in ranked.iter().enumerate() {
            for (fi, base_fut) in fut_states.iter().enumerate() {
                let mut f = base_fut.clone();
                let mut f_dug = dug;
                let mut f_locks = locks;
                let (_, ds0) = apply_inputs(&mut f, inputs0);
                f_dug += ds0 as u16;
                f_locks += 1;

                let mut dead = f.is_top_out();
                for _ in 0..4 {
                    if dead || f_dug >= 100 {
                        break;
                    }
                    let (fobs, _, _) = make_obs(&f, 100, f_dug, f_locks);
                    match follower.decide(&fobs, None) {
                        Ok(Decision::Play { inputs, .. }) => {
                            let (_, ds) = apply_inputs(&mut f, &inputs);
                            f_dug += ds as u16;
                            f_locks += 1;
                            if f.is_top_out() {
                                dead = true;
                            }
                        }
                        _ => {
                            dead = true;
                            break;
                        }
                    }
                }
                let progress = if dead {
                    -20.0
                } else {
                    let dug_delta = (f_dug - dug) as f64;
                    let (end_obs, _, _) = make_obs(&f, 100, f_dug, f_locks);
                    let net_cost = follower.eval_net_cost(&end_obs).unwrap_or(4.0);
                    dug_delta - net_cost
                };
                writeln!(
                    out,
                    "{},{},{},{:.4},{},{:.5}",
                    bi, seed, rank, gap_rows, fi, progress
                )
                .unwrap();
            }
        }
        out.flush().unwrap();
        if (bi + 1) % 4 == 0 || bi + 1 == seeds.len() {
            eprintln!(
                "All-moves audit: {}/{} boards ({:.1}s elapsed, K={} moves on last)",
                bi + 1,
                seeds.len(),
                t0_all.elapsed().as_secs_f64(),
                ranked.len()
            );
        }
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }
    let mut mode = "full100l".to_string();
    let mut seed_file = String::new();
    let mut arms_str = "shipped,clean_cap,greedy_dig,lse_167,refill_info".to_string();
    let mut futures = 16usize;
    let mut threads = 4usize;
    let mut out_path = String::new();

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--mode" => {
                i += 1;
                mode = args[i].clone();
            }
            "--seed-file" => {
                i += 1;
                seed_file = args[i].clone();
            }
            "--arms" => {
                i += 1;
                arms_str = args[i].clone();
            }
            "--futures" => {
                i += 1;
                futures = args[i].parse().expect("futures");
            }
            "--threads" => {
                i += 1;
                threads = args[i].parse().expect("threads");
            }
            "--out" => {
                i += 1;
                out_path = args[i].clone();
            }
            other => panic!("unknown arg: {}", other),
        }
        i += 1;
    }

    match mode.as_str() {
        "full100l" => {
            let arms: Vec<&str> = arms_str.split(',').collect();
            run_full100l(&seed_file, &arms, threads, &out_path);
        }
        "allmoves" => {
            run_allmoves(&seed_file, futures, threads, &out_path);
        }
        other => panic!("unknown mode: {}", other),
    }
}

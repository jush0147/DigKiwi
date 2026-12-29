use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{fast::idx_to_color, kite::deadline::Config as NcConfig},
    decision::{Bound, Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::rc::Rc;
use std::time::Instant;

fn make_obs(st: &Stacker, total_lines: u16, dug: u16, locked: u16) -> (Observation, usize) {
    let mut rows = [0u16; 20];
    let mut top_y = 0usize;
    for ((y, x), _) in st.matrix() {
        let yi = y as usize;
        if yi < 20 {
            rows[yi] |= 1u16 << (x as u16);
            if yi + 1 > top_y {
                top_y = yi + 1;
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
        garbage_rows: st.garbage_rows() as u16,
        remaining: total_lines - dug,
        locked,
    };
    (obs, top_y)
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
        let (obs, _) = make_obs(&st, 100, dug, locks);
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

fn build_arm(arm: &str, target_locks: usize, threads: usize) -> Engine {
    let mut eng = Engine::new(Strategy::WideV2).expect("engine");
    eng.learn();
    eng.set_target_locks(Some(target_locks));
    match arm {
        "base_331" => {
            eng.sample(4, threads);
        }
        "fix_all_48w" => {
            eng.sample(4, threads);
            eng.set_deadline_all_roots(true);
        }
        "fix_all_192w" => {
            eng.sample(16, threads);
            eng.set_deadline_all_roots(true);
        }
        "nc_deadline" => {
            eng.sample(4, threads);
            eng.set_deadline_all_roots(true);
            eng.set_deadline_nc(Some(NcConfig {
                top_k: 4,
                rollouts: 24,
                follower_w: 128,
                follower_width: 36,
                follower_worlds: 6,
            }));
        }
        "nc_deadline_16" => {
            eng.sample(4, threads);
            eng.set_deadline_all_roots(true);
            eng.set_deadline_nc(Some(NcConfig {
                top_k: 4,
                rollouts: 16,
                follower_w: 192,
                follower_width: 64,
                follower_worlds: 12,
            }));
        }
        other => panic!("unknown arm: {}", other),
    }
    eng
}

fn make_30l_stacker(rules: Rc<Ruleset>, seed: u64) -> Stacker {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.garbage.total_lines = Some(30);
    Stacker::new(rules, cfg)
}

fn reach_endgame_board(
    rules: Rc<Ruleset>,
    seed: u64,
    target_rem: u16,
    driver: &mut Engine,
) -> Option<(Stacker, u16, u16, Vec<char>)> {
    let total_lines = 30u16;
    let mut st = make_30l_stacker(rules, seed);
    let mut dug = 0u16;
    // Offset by 70 (0 mod 7) so Observation::validate() (locked >= 100 - remaining) holds
    // with exact 7-bag phase preserved.
    let mut locks = 70u16;
    while dug < total_lines && !st.is_top_out() {
        let rem = total_lines - dug;
        if rem == target_rem {
            let (obs, _) = make_obs(&st, total_lines, dug, locks);
            if let Ok(mask) = obs.bag_mask() {
                if obs.hold.is_some() {
                    let residual: Vec<char> = (0..7)
                        .filter(|&i| (mask & (1u8 << i)) != 0)
                        .map(|i| idx_to_color(i).as_char())
                        .collect();
                    return Some((st, dug, locks, residual));
                }
            }
        }
        if rem < target_rem {
            return None;
        }
        let (obs, _) = make_obs(&st, total_lines, dug, locks);
        match driver.decide(&obs, None).ok()? {
            Decision::Play { inputs, .. } => {
                let (_, ds) = apply_inputs(&mut st, &inputs);
                dug += ds as u16;
                locks += 1;
            }
            _ => return None,
        }
    }
    None
}

fn splitmix64(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = x;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

fn eval_one(
    eng: &mut Engine,
    base_st: &Stacker,
    base_dug: u16,
    base_locks: u16,
    target_locks: u16,
) -> (u8, u16, f64, f64, usize, usize, usize) {
    let total_lines = 30u16;
    let mut st = base_st.clone();
    let mut dug = base_dug;
    let mut locks = base_locks;
    eng.set_target_locks(Some(target_locks as usize));
    let (trig0, sw0) = eng.deadline_nc_stats();
    let bound = Bound {
        target: target_locks,
    };

    let mut total_ms = 0.0f64;
    let mut max_ms = 0.0f64;
    let mut grav_violations = 0usize;
    let mut decisions = 0u16;

    while dug < total_lines && locks < target_locks && !st.is_top_out() {
        let (obs, top_y) = make_obs(&st, total_lines, dug, locks);
        // Jstris 100L natural gravity: 0.8s/row * (19 - top_y) + 0.5s lock delay.
        // Conservative legal margin (same as #332): 0.625 * 800 * (19 - top_y) - 400 ms, floor 200ms.
        let legal_ms = (500.0 * (19isize - top_y as isize).max(0) as f64 - 400.0).max(200.0);
        let t0 = Instant::now();
        let dec = eng.decide(&obs, Some(bound)).expect("decide");
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        match dec {
            Decision::Play { inputs, .. } => {
                decisions += 1;
                total_ms += ms;
                if ms > max_ms {
                    max_ms = ms;
                }
                if ms > legal_ms {
                    grav_violations += 1;
                }
                let (_, ds) = apply_inputs(&mut st, &inputs);
                dug += ds as u16;
                locks += 1;
            }
            Decision::Stop { .. } | Decision::NoMove => break,
        }
    }

    let won = u8::from(dug >= total_lines && locks <= target_locks && !st.is_top_out());
    let (trig1, sw1) = eng.deadline_nc_stats();
    (won, decisions, total_ms, max_ms, grav_violations, trig1 - trig0, sw1 - sw0)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }

    let mut seed_file = String::new();
    let mut futures = 16usize;
    let mut threads = 4usize;
    let mut arms_str = "base_331,fix_all_48w,fix_all_192w,nc_deadline".to_string();
    let mut out_path = String::new();

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seed-file" => {
                i += 1;
                seed_file = args[i].clone();
            }
            "--futures" => {
                i += 1;
                futures = args[i].parse().expect("futures");
            }
            "--threads" => {
                i += 1;
                threads = args[i].parse().expect("threads");
            }
            "--arms" => {
                i += 1;
                arms_str = args[i].clone();
            }
            "--out" => {
                i += 1;
                out_path = args[i].clone();
            }
            other => panic!("unknown arg: {}", other),
        }
        i += 1;
    }

    let arms: Vec<&str> = arms_str.split(',').collect();
    let file = File::open(&seed_file).expect("open seed file");
    let mut board_specs: Vec<(u64, u16)> = Vec::new();
    for line in BufReader::new(file).lines() {
        let line = line.expect("read line");
        let t = line.trim();
        if t.is_empty() || t.starts_with('#') {
            continue;
        }
        let parts: Vec<&str> = t.split_whitespace().collect();
        let seed: u64 = parts[0].parse().expect("seed");
        let rem: u16 = parts[1].parse().expect("rem");
        board_specs.push((seed, rem));
    }

    let mut out = BufWriter::new(File::create(&out_path).expect("create out"));
    writeln!(
        out,
        "board_idx,board_seed,rem,future_idx,arm,won,decisions,total_ms,max_ms,grav_viol,nc_trig,nc_sw"
    )
    .unwrap();

    let rules = Rc::new(Ruleset::jstris_180());
    let mut driver = Engine::new(Strategy::WideV2).expect("driver");
    driver.sample(4, threads);
    driver.learn();
    driver.set_target_locks(Some(0)); // pure midgame pace while generating steady-state boards

    let mut engines: Vec<Engine> = arms
        .iter()
        .map(|&arm| build_arm(arm, 161, threads))
        .collect();

    let t_start = Instant::now();
    for (b_idx, &(b_seed, target_rem)) in board_specs.iter().enumerate() {
        let Some((snap_st, base_dug, base_locks, residual)) =
            reach_endgame_board(rules.clone(), b_seed, target_rem, &mut driver)
        else {
            eprintln!("WARN: board {} (seed {}, rem {}) skipped", b_idx, b_seed, target_rem);
            continue;
        };
        let target_locks = base_locks + 12;

        for f_idx in 0..futures {
            let p_seed = splitmix64(b_seed ^ ((f_idx as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15)));
            let h_seed = splitmix64(b_seed ^ ((f_idx as u64 + 1001).wrapping_mul(0xbf58476d1ce4e5b9)));
            let mut fut_st = snap_st.clone();
            fut_st.resample_unseen(p_seed, h_seed, residual.clone());

            for (ai, &arm) in arms.iter().enumerate() {
                let (won, decs, total_ms, max_ms, grav_viol, trig, sw) =
                    eval_one(&mut engines[ai], &fut_st, base_dug, base_locks, target_locks);
                writeln!(
                    out,
                    "{},{},{},{},{},{},{},{:.2},{:.2},{},{},{}",
                    b_idx, b_seed, target_rem, f_idx, arm, won, decs, total_ms, max_ms, grav_viol,
                    trig, sw
                )
                .unwrap();
            }
        }
        out.flush().unwrap();
        if (b_idx + 1) % 4 == 0 || b_idx + 1 == board_specs.len() {
            eprintln!(
                "Completed {}/{} boards ({:.1}s elapsed)",
                b_idx + 1,
                board_specs.len(),
                t_start.elapsed().as_secs_f64()
            );
        }
    }
}

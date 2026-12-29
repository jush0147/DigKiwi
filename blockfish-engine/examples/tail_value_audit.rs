use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::fast::idx_to_color,
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::rc::Rc;
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Mutex,
};
use std::time::Instant;

fn make_obs(st: &Stacker, total_lines: u16, dug: u16, locked: u16) -> (Observation, usize, usize, usize) {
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
    // Count cells directly covering the top garbage hole column
    let mut cover_top = 0usize;
    if g > 0 {
        let hole0 = ((!rows[g - 1]) & 1023).trailing_zeros() as u16;
        for y in g..top_y.min(20) {
            if (rows[y] & (1u16 << hole0)) != 0 {
                cover_top += 1;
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
    (obs, cap_cells, cap_h, cover_top)
}

fn hole_features(obs: &Observation) -> (usize, usize) {
    let g = obs.garbage_rows as usize;
    let mut cols = Vec::with_capacity(g);
    for d in 0..g {
        let r = obs.rows[g - 1 - d];
        cols.push(((!r) & 1023).trailing_zeros() as isize);
    }
    let mut adj_near = 0usize;
    let mut adj_deep = 0usize;
    for i in 0..cols.len().saturating_sub(1) {
        let dist = (cols[i] - cols[i + 1]).unsigned_abs();
        if i < 3 {
            adj_near += dist;
        } else {
            adj_deep += dist;
        }
    }
    (adj_near, adj_deep)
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
        let (obs, _, _, _) = make_obs(&st, 100, dug, locks);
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

fn splitmix64(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = x;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }

    let mut seed_file = String::new();
    let mut futures = 64usize;
    let mut horizon = 10usize;
    let mut threads = 4usize;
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
            "--horizon" => {
                i += 1;
                horizon = args[i].parse().expect("horizon");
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

    let file = File::open(&seed_file).expect("open seed file");
    let mut seeds = Vec::new();
    for line in BufReader::new(file).lines() {
        let line = line.expect("read line");
        let t = line.trim();
        if t.is_empty() || t.starts_with('#') {
            continue;
        }
        seeds.push(t.split_whitespace().next().unwrap().parse::<u64>().unwrap());
    }

    let n_boards = seeds.len();
    let next_idx = AtomicUsize::new(0);
    let done_cnt = AtomicUsize::new(0);
    let rows_out: Mutex<Vec<String>> = Mutex::new(Vec::with_capacity(n_boards * futures));
    let t0_all = Instant::now();

    std::thread::scope(|scope| {
        for _ in 0..threads {
            let seeds_ref = &seeds;
            let next_ref = &next_idx;
            let done_ref = &done_cnt;
            let out_ref = &rows_out;
            scope.spawn(move || {
                let rules = Rc::new(Ruleset::jstris_180());
                // Fast steady-state board generator (12w 1-thread; stationary distribution at dug=50)
                let mut driver = Engine::new(Strategy::WideV2).expect("driver");
                driver.sample(1, 1);
                driver.learn();
                driver.set_narrow(Some((256, 88)));

                // Follower for 10-lock continuations (12w narrow 128/44, exact #285/#332 follower)
                let mut follower = Engine::new(Strategy::WideV2).expect("follower");
                follower.sample(1, 1);
                follower.learn();
                follower.set_narrow(Some((128, 44)));

                loop {
                    let bi = next_ref.fetch_add(1, Ordering::Relaxed);
                    if bi >= seeds_ref.len() {
                        break;
                    }
                    let seed = seeds_ref[bi];
                    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
                    let mut dug = 0u16;
                    let mut locks = 0u16;
                    while dug < 50 && !st.is_top_out() {
                        let (obs, _, _, _) = make_obs(&st, 100, dug, locks);
                        match driver.decide(&obs, None).expect("decide") {
                            Decision::Play { inputs, .. } => {
                                let (_, ds) = apply_inputs(&mut st, &inputs);
                                dug += ds as u16;
                                locks += 1;
                            }
                            _ => break,
                        }
                    }
                    if st.is_top_out() || dug < 50 || dug >= 70 {
                        continue;
                    }
                    let (obs0, cap_cells, cap_h, cover_top) = make_obs(&st, 100, dug, locks);
                    let Ok(mask0) = obs0.bag_mask() else { continue };
                    let Some(hold_c) = obs0.hold else { continue };
                    let Some(static_cost) = follower.eval_full_cost(&obs0) else {
                        continue;
                    };
                    let (adj_near, adj_deep) = hole_features(&obs0);
                    let residual: Vec<char> = (0..7)
                        .filter(|&i| (mask0 & (1u8 << i)) != 0)
                        .map(|i| idx_to_color(i).as_char())
                        .collect();

                    let mut local_lines = Vec::with_capacity(futures);
                    for fi in 0..futures {
                        let p_seed =
                            splitmix64(seed ^ ((fi as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15)));
                        let h_seed =
                            splitmix64(seed ^ ((fi as u64 + 1001).wrapping_mul(0xbf58476d1ce4e5b9)));
                        let mut f = st.clone();
                        f.resample_unseen(p_seed, h_seed, residual.clone());
                        let mut f_dug = dug;
                        let mut f_locks = locks;
                        let mut dead = false;
                        for _ in 0..horizon {
                            if f_dug >= 100 || f.is_top_out() {
                                break;
                            }
                            let (fobs, _, _, _) = make_obs(&f, 100, f_dug, f_locks);
                            match follower.decide(&fobs, None) {
                                Ok(Decision::Play { inputs, .. }) => {
                                    let (_, ds) = apply_inputs(&mut f, &inputs);
                                    f_dug += ds as u16;
                                    f_locks += 1;
                                    if f.is_top_out() {
                                        dead = true;
                                        break;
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
                            let (end_obs, _, _, _) = make_obs(&f, 100, f_dug, f_locks);
                            let end_cost = follower.eval_full_cost(&end_obs).unwrap_or(4.0);
                            dug_delta - end_cost
                        };
                        local_lines.push(format!(
                            "{},{},{:.5},{},{},{},{},{},{},{},{},{},{:.5}",
                            bi,
                            seed,
                            static_cost,
                            cap_cells,
                            cap_h,
                            cover_top,
                            obs0.garbage_rows,
                            hold_c,
                            obs0.current,
                            adj_near,
                            adj_deep,
                            fi,
                            progress
                        ));
                    }
                    {
                        let mut guard = out_ref.lock().unwrap();
                        guard.extend(local_lines);
                    }
                    let d = done_ref.fetch_add(1, Ordering::Relaxed) + 1;
                    if d % 8 == 0 || d == n_boards {
                        eprintln!(
                            "Completed {}/{} boards ({:.1}s elapsed)",
                            d,
                            n_boards,
                            t0_all.elapsed().as_secs_f64()
                        );
                    }
                }
            });
        }
    });

    let mut out = BufWriter::new(File::create(&out_path).expect("create out"));
    writeln!(
        out,
        "board_idx,seed,static_cost,cap_cells,cap_h,cover_top,g,hold,cur,adj_near,adj_deep,future_idx,progress"
    )
    .unwrap();
    let lines = rows_out.into_inner().unwrap();
    for l in lines {
        writeln!(out, "{}", l).unwrap();
    }
    out.flush().unwrap();
}

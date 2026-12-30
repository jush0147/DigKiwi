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

fn make_obs(st: &Stacker, total_lines: u16, dug: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((y, x), _) in st.matrix() {
        let yi = y as usize;
        if yi < 20 {
            rows[yi] |= 1u16 << (x as u16);
        }
    }
    let snap = st.snapshot().expect("snapshot");
    Observation {
        rows,
        current: snap.queue[0].as_char(),
        hold: snap.hold.map(|c| c.as_char()),
        next: [
            snap.queue[1].as_char(),
            snap.queue[2].as_char(),
            snap.queue[3].as_char(),
            snap.queue[4].as_char(),
            snap.queue[5].as_char(),
        ],
        garbage_rows: st.garbage_rows() as u16,
        remaining: total_lines - dug,
        locked,
    }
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
        let obs = make_obs(&st, 100, dug, locks);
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

/// Runs `first_inputs` followed by `horizon` locks of `player`, returning
/// `(prog_h4, prog_h8, prog_h12, prog_h20, dug_h20, dead)` where
/// `prog_h = dug_delta - eval_full_cost(obs_h)` (or -20.0 on topout).
fn rollout_curve(
    base_fut: &Stacker,
    base_dug: u16,
    base_locks: u16,
    first_inputs: &[Input],
    player: &mut Engine,
    horizon: usize,
) -> ([f64; 4], f64, bool) {
    let mut f = base_fut.clone();
    let mut f_dug = base_dug;
    let mut f_locks = base_locks;
    let (_, ds0) = apply_inputs(&mut f, first_inputs);
    f_dug += ds0 as u16;
    f_locks += 1;

    let mut dead = f.is_top_out();
    let checkpoints = [4usize, 8, 12, 20];
    let mut out = [-20.0f64; 4];

    for step in 1..=horizon {
        if !dead && f_dug < 100 {
            let obs = make_obs(&f, 100, f_dug, f_locks);
            match player.decide(&obs, None) {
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
                }
            }
        }
        for (ci, &cp) in checkpoints.iter().enumerate() {
            if step == cp {
                out[ci] = if dead {
                    -20.0
                } else {
                    let dug_d = (f_dug - base_dug) as f64;
                    let end_obs = make_obs(&f, 100, f_dug, f_locks);
                    let end_cost = player.eval_full_cost(&end_obs).unwrap_or(4.0);
                    dug_d - end_cost
                };
            }
        }
    }
    let raw_dug = if dead { -20.0 } else { (f_dug - base_dug) as f64 };
    (out, raw_dug, dead)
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
                // Fast board driver to reach steady state (dug >= 30)
                let mut fast_drv = Engine::new(Strategy::WideV2).expect("fast_drv");
                fast_drv.sample(1, 1);
                fast_drv.learn();
                fast_drv.set_narrow(Some((256, 88)));

                // Exact shipped 48w player (1-thread for lock-free board parallelism)
                let mut shipped = Engine::new(Strategy::WideV2).expect("shipped");
                shipped.sample(4, 1);
                shipped.learn();

                // Exact mp108_g25 player (1-thread, identical decisions to 4-thread when below limit)
                let mut mp = Engine::new(Strategy::WideV2).expect("mp");
                mp.sample(4, 1);
                mp.learn();
                mp.set_mean_patience(108, 0.25, 1);

                // Weak 12w (128, 44) internal follower (same as MeanPatient's internal follower)
                let mut fol12 = Engine::new(Strategy::WideV2).expect("fol12");
                fol12.sample(1, 1);
                fol12.learn();
                fol12.set_narrow(Some((128, 44)));

                loop {
                    let bi = next_ref.fetch_add(1, Ordering::Relaxed);
                    if bi >= seeds_ref.len() {
                        break;
                    }
                    let seed = seeds_ref[bi];
                    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
                    let mut dug = 0u16;
                    let mut locks = 0u16;

                    // Play to steady state (dug >= 30)
                    while dug < 30 && !st.is_top_out() {
                        let obs = make_obs(&st, 100, dug, locks);
                        match fast_drv.decide(&obs, None).expect("decide") {
                            Decision::Play { inputs, .. } => {
                                let (_, ds) = apply_inputs(&mut st, &inputs);
                                dug += ds as u16;
                                locks += 1;
                            }
                            _ => break,
                        }
                    }

                    // Find the FIRST disagreement between shipped (48w) and mp108_g25 at dug in [30, 65]
                    let mut found: Option<(Vec<Input>, Vec<Input>, Vec<char>)> = None;
                    while dug <= 65 && !st.is_top_out() {
                        let obs = make_obs(&st, 100, dug, locks);
                        let Ok(mask) = obs.bag_mask() else { break };
                        let dec_s = shipped.decide(&obs, None).expect("shipped");
                        let dec_m = mp.decide(&obs, None).expect("mp");
                        match (dec_s, dec_m) {
                            (
                                Decision::Play {
                                    piece: ps,
                                    row: rs,
                                    column: cs,
                                    rotation: rots,
                                    inputs: ins_s,
                                },
                                Decision::Play {
                                    piece: pm,
                                    row: rm,
                                    column: cm,
                                    rotation: rotm,
                                    inputs: ins_m,
                                },
                            ) => {
                                if (ps, rs, cs, rots) != (pm, rm, cm, rotm) {
                                    let residual: Vec<char> = (0..7)
                                        .filter(|&i| (mask & (1u8 << i)) != 0)
                                        .map(|i| idx_to_color(i).as_char())
                                        .collect();
                                    found = Some((ins_s, ins_m, residual));
                                    break;
                                }
                                let (_, ds) = apply_inputs(&mut st, &ins_s);
                                dug += ds as u16;
                                locks += 1;
                            }
                            _ => break,
                        }
                    }

                    let Some((ins_s, ins_m, residual)) = found else {
                        continue;
                    };

                    let mut local_lines = Vec::with_capacity(futures);
                    for fi in 0..futures {
                        let p_seed =
                            splitmix64(seed ^ ((fi as u64 + 1).wrapping_mul(0x9e3779b97f4a7c15)));
                        let h_seed =
                            splitmix64(seed ^ ((fi as u64 + 1001).wrapping_mul(0xbf58476d1ce4e5b9)));
                        let mut fut = st.clone();
                        fut.resample_unseen(p_seed, h_seed, residual.clone());

                        // 1. Weak 12w (128, 44) follower at H=4 (MeanPatient's own internal objective)
                        let (s12, _, _) = rollout_curve(&fut, dug, locks, &ins_s, &mut fol12, 4);
                        let (m12, _, _) = rollout_curve(&fut, dug, locks, &ins_m, &mut fol12, 4);

                        // 2. Exact shipped 48w player at H=4, 8, 12, 20 + raw dug_20 (zero net.bin!)
                        let (s48, sdug20, _) =
                            rollout_curve(&fut, dug, locks, &ins_s, &mut shipped, 20);
                        let (m48, mdug20, _) =
                            rollout_curve(&fut, dug, locks, &ins_m, &mut shipped, 20);

                        local_lines.push(format!(
                            "{},{},{},{},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5}",
                            bi,
                            seed,
                            dug,
                            fi,
                            s12[0],
                            m12[0],
                            s48[0],
                            m48[0],
                            s48[1],
                            m48[1],
                            s48[2],
                            m48[2],
                            s48[3],
                            m48[3],
                            sdug20,
                            mdug20
                        ));
                    }
                    {
                        let mut guard = out_ref.lock().unwrap();
                        guard.extend(local_lines);
                    }
                    let d = done_ref.fetch_add(1, Ordering::Relaxed) + 1;
                    eprintln!(
                        "Completed {}/{} disagreement boards ({:.1}s elapsed)",
                        d,
                        n_boards,
                        t0_all.elapsed().as_secs_f64()
                    );
                }
            });
        }
    });

    let mut out = BufWriter::new(File::create(&out_path).expect("create out"));
    writeln!(
        out,
        "board_idx,seed,dug,future_idx,s12_h4,m12_h4,s48_h4,m48_h4,s48_h8,m48_h8,s48_h12,m48_h12,s48_h20,m48_h20,s48_dug20,m48_dug20"
    )
    .unwrap();
    let lines = rows_out.into_inner().unwrap();
    for l in lines {
        writeln!(out, "{}", l).unwrap();
    }
    out.flush().unwrap();
}

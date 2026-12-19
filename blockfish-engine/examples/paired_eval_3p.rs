//! Independent unconditional paired evaluation runner for Original Wide (V0), V2 Wide, and Convert.
//! Only public Next-5 Observation reaches decision::Engine; bound is always None (no early stop).
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    convert::TryInto,
    io::{self, BufRead, Write},
    rc::Rc,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

fn thread_cpu_us() -> u64 {
    let mut ts = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    unsafe {
        libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut ts);
    }
    (ts.tv_sec as u64) * 1_000_000 + (ts.tv_nsec as u64) / 1_000
}

fn fnv1a_update(mut h: u64, bytes: &[u8]) -> u64 {
    for &b in bytes {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

fn input_code(inp: Input) -> u8 {
    match inp {
        Input::Left => b'L',
        Input::Right => b'R',
        Input::CW => b'C',
        Input::CCW => b'W',
        Input::Rot180 => b'2',
        Input::SD => b'S',
        Input::HD => b'H',
        Input::Hold => b'O',
    }
}

fn quantile(sorted: &[u64], num: usize, den: usize) -> u64 {
    if sorted.is_empty() {
        return 0;
    }
    let idx = (sorted.len().saturating_sub(1) * num) / den;
    sorted[idx]
}

fn run_one(
    engine: &mut Engine,
    arm_name: &str,
    strategy: Strategy,
    seed: u64,
    rules: &Rc<Ruleset>,
) -> String {
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut holds: u32 = 0;
    let mut inputs_total: u32 = 0;
    let mut max_stack_height: u16 = 0;
    let mut cleared_at_100: Option<u16> = None;
    let mut cleared_at_140: Option<u16> = None;
    let mut cleared_at_161: Option<u16> = None;
    let mut convert_evals: u32 = 0;
    let mut convert_switches: u32 = 0;
    let mut move_walls: Vec<u64> = Vec::with_capacity(220);
    let mut slow_250ms_raw: u32 = 0;
    let mut paths_hash: u64 = 0xcbf29ce484222325;

    let cpu_start = thread_cpu_us();
    let wall_start = Instant::now();

    let status = loop {
        if locked == 100 && cleared_at_100.is_none() {
            cleared_at_100 = Some(100 - remaining);
        }
        if locked == 140 && cleared_at_140.is_none() {
            cleared_at_140 = Some(100 - remaining);
        }
        if locked == 161 && cleared_at_161.is_none() {
            cleared_at_161 = Some(100 - remaining);
        }
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        if locked == 1000 {
            break "cap1000";
        }
        let mut rows = [0u16; 20];
        let mut top_row: u16 = 0;
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
            if i + 1 > top_row {
                top_row = i + 1;
            }
        }
        if top_row > max_stack_height {
            max_stack_height = top_row;
        }
        let obs = Observation {
            current: st.current_piece_type().expect("missing active piece"),
            next: st.next().try_into().expect("expected 5 previews"),
            hold: st.held(),
            garbage_rows: st.garbage_rows() as u16,
            remaining,
            locked,
            rows,
        };
        let t0 = Instant::now();
        let decision = engine.decide(&obs, None).expect("engine decide error");
        let dt_us = t0.elapsed().as_micros() as u64;
        if strategy == Strategy::Convert {
            let alloc = engine.allocation()[0];
            if alloc >= 1 {
                convert_evals += 1;
            }
            if alloc == 2 {
                convert_switches += 1;
            }
        }
        match decision {
            Decision::Stop { .. } => break "stop",
            Decision::NoMove => break "no_move",
            Decision::Play { mut inputs, .. } => {
                let n_keys = inputs.len() as u64;
                inputs_total += n_keys as u32;
                if inputs.first() == Some(&Input::Hold) {
                    holds += 1;
                }
                let mut buf = [0u8; 32];
                let len = inputs.len().min(31);
                for (k, &inp) in inputs.iter().take(len).enumerate() {
                    buf[k] = input_code(inp);
                }
                buf[len] = b'\n';
                paths_hash = fnv1a_update(paths_hash, &buf[..=len]);

                move_walls.push(dt_us);
                if dt_us > 250_000 {
                    slow_250ms_raw += 1;
                }

                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                let dug = st.hard_drop().1 as u16;
                assert!(dug <= 1);
                remaining -= dug;
                locked += 1;
            }
        }
    };

    let cpu_us = thread_cpu_us().saturating_sub(cpu_start);
    let wall_us = wall_start.elapsed().as_micros() as u64;
    move_walls.sort_unstable();
    let cleared = 100 - remaining;
    let digs_at_100 = cleared_at_100.unwrap_or(cleared);
    let digs_at_140 = cleared_at_140.unwrap_or(cleared);
    let digs_at_161 = cleared_at_161.unwrap_or(cleared);

    json!({
        "seed": seed.to_string(),
        "strategy": arm_name,
        "status": status,
        "pieces": locked,
        "cleared": cleared,
        "digs_at_100": digs_at_100,
        "digs_at_140": digs_at_140,
        "digs_at_161": digs_at_161,
        "holds": holds,
        "inputs_total": inputs_total,
        "max_stack_height": max_stack_height,
        "convert_evals": convert_evals,
        "convert_switches": convert_switches,
        "cpu_us": cpu_us,
        "wall_us": wall_us,
        "move_p50_us": quantile(&move_walls, 50, 100),
        "move_p95_us": quantile(&move_walls, 95, 100),
        "move_p99_us": quantile(&move_walls, 99, 100),
        "move_max_us": move_walls.last().copied().unwrap_or(0),
        "slow_250ms_raw": slow_250ms_raw,
        "paths_hash": format!("{:016x}", paths_hash),
    })
    .to_string()
}

fn parse_arm(name: &str) -> (&'static str, Strategy) {
    match name {
        "wide_v0" => {
            assert!(
                cfg!(feature = "legacy-v0-landings"),
                "arm wide_v0 requires --features legacy-v0-landings"
            );
            ("wide_v0", Strategy::Wide)
        }
        "wide_v2" => {
            assert!(
                !cfg!(feature = "legacy-v0-landings"),
                "arm wide_v2 must be built WITHOUT legacy-v0-landings"
            );
            ("wide_v2", Strategy::Wide)
        }
        "convert" => {
            assert!(
                !cfg!(feature = "legacy-v0-landings"),
                "arm convert must be built WITHOUT legacy-v0-landings"
            );
            ("convert", Strategy::Convert)
        }
        other => panic!("unsupported arm: {other}"),
    }
}

fn main() {
    let mut threads: usize = 4;
    let mut arms_arg: Option<String> = None;
    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--threads" => {
                threads = args
                    .next()
                    .expect("missing --threads value")
                    .parse()
                    .expect("invalid --threads");
            }
            "--arms" => {
                arms_arg = Some(args.next().expect("missing --arms value"));
            }
            other => panic!("unknown arg: {other}"),
        }
    }
    let arms_str = arms_arg.unwrap_or_else(|| {
        if cfg!(feature = "legacy-v0-landings") {
            "wide_v0".to_string()
        } else {
            "wide_v2,convert".to_string()
        }
    });
    let arms: Vec<(&'static str, Strategy)> = arms_str.split(',').map(parse_arm).collect();

    let stdin = io::stdin();
    let seeds: Vec<u64> = stdin
        .lock()
        .lines()
        .map(|l| l.expect("stdin read error"))
        .map(|l| l.trim().to_string())
        .filter(|l| !l.is_empty())
        .map(|l| l.parse::<u64>().expect("invalid u64 seed"))
        .collect();

    let n_jobs = seeds.len() * arms.len();
    let seeds = Arc::new(seeds);
    let arms = Arc::new(arms);
    let next_idx = Arc::new(AtomicUsize::new(0));
    let out_lock = Arc::new(Mutex::new(io::BufWriter::new(io::stdout())));
    let n_threads = threads.max(1).min(n_jobs.max(1));

    let mut handles = Vec::with_capacity(n_threads);
    for _ in 0..n_threads {
        let seeds = Arc::clone(&seeds);
        let arms = Arc::clone(&arms);
        let next_idx = Arc::clone(&next_idx);
        let out_lock = Arc::clone(&out_lock);
        handles.push(thread::spawn(move || {
            let rules = Rc::new(Ruleset::jstris_180());
            let mut engines: Vec<Engine> = arms
                .iter()
                .map(|&(_, s)| Engine::new(s).expect("failed to init engine"))
                .collect();
            loop {
                let job = next_idx.fetch_add(1, Ordering::Relaxed);
                if job >= seeds.len() * arms.len() {
                    break;
                }
                let seed = seeds[job / arms.len()];
                let arm_idx = job % arms.len();
                let (arm_name, strat) = arms[arm_idx];
                let line = run_one(&mut engines[arm_idx], arm_name, strat, seed, &rules);
                let mut w = out_lock.lock().unwrap();
                writeln!(w, "{line}").expect("stdout write error");
            }
        }));
    }
    for h in handles {
        h.join().expect("worker panicked");
    }
    out_lock.lock().unwrap().flush().expect("flush error");
}

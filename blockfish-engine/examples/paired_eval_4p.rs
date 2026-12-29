//! Independent unconditional paired evaluation runner for Flux, Kite, Wide, and Pivot.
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
    str::FromStr,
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

fn run_one(engine: &mut Engine, strategy: Strategy, seed: u64, rules: &Rc<Ruleset>) -> String {
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut holds: u32 = 0;
    let mut inputs_total: u32 = 0;
    let mut max_stack_height: u16 = 0;
    let mut cleared_at_100: Option<u16> = None;
    let mut cleared_at_140: Option<u16> = None;
    let mut cleared_at_161: Option<u16> = None;
    let mut move_walls: Vec<u64> = Vec::with_capacity(220);
    let mut slow_250ms_raw: u32 = 0;
    let mut slow_250ms_io: u32 = 0;
    let mut overtime_250ms_io_us: u64 = 0;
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
        match decision {
            Decision::Stop { .. } => break "stop",
            Decision::Leave { .. } => break "leave",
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
                let eff_us = dt_us + 40_000 + 5_000 * n_keys;
                if eff_us > 250_000 {
                    slow_250ms_io += 1;
                    overtime_250ms_io_us += eff_us - 250_000;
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
    let cleared = 100 - remaining;
    let c100 = cleared_at_100.unwrap_or(cleared);
    let c140 = cleared_at_140.unwrap_or(cleared);
    let c161 = cleared_at_161.unwrap_or(cleared);

    let sum_wall: u64 = move_walls.iter().sum();
    let mean_wall = if move_walls.is_empty() {
        0
    } else {
        sum_wall / move_walls.len() as u64
    };
    move_walls.sort_unstable();
    let p50 = quantile(&move_walls, 50, 100);
    let p95 = quantile(&move_walls, 95, 100);
    let p99 = quantile(&move_walls, 99, 100);
    let pmax = *move_walls.last().unwrap_or(&0);

    json!({
        "seed": seed.to_string(),
        "strategy": strategy,
        "status": status,
        "pieces": locked,
        "cleared": cleared,
        "holds": holds,
        "inputs_total": inputs_total,
        "max_stack_height": max_stack_height,
        "cleared_at_100": c100,
        "cleared_at_140": c140,
        "cleared_at_161": c161,
        "cpu_us": cpu_us,
        "wall_us": wall_us,
        "move_wall_mean_us": mean_wall,
        "move_wall_p50_us": p50,
        "move_wall_p95_us": p95,
        "move_wall_p99_us": p99,
        "move_wall_max_us": pmax,
        "slow_250ms_raw": slow_250ms_raw,
        "slow_250ms_io": slow_250ms_io,
        "overtime_250ms_io_us": overtime_250ms_io_us,
        "paths_hash": format!("{:016x}", paths_hash),
    })
    .to_string()
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut threads: usize = 4;
    let mut strategies = vec![
        Strategy::Flux,
        Strategy::Kite,
        Strategy::Wide,
        Strategy::Pivot,
    ];
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--threads" => {
                i += 1;
                threads = args[i].parse().expect("bad --threads");
            }
            "--strategies" => {
                i += 1;
                strategies = args[i]
                    .split(',')
                    .map(|s| Strategy::from_str(s.trim()).expect("bad strategy"))
                    .collect();
            }
            other => panic!("unknown arg: {}", other),
        }
        i += 1;
    }

    let seeds: Vec<u64> = io::stdin()
        .lock()
        .lines()
        .map(|l| l.unwrap())
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.trim().parse::<u64>().expect("bad seed"))
        .collect();

    let next_idx = Arc::new(AtomicUsize::new(0));
    let seeds = Arc::new(seeds);
    let strategies = Arc::new(strategies);
    let out = Arc::new(Mutex::new(Vec::<String>::with_capacity(
        seeds.len() * strategies.len(),
    )));

    let mut handles = Vec::new();
    for _ in 0..threads.max(1) {
        let next_idx = Arc::clone(&next_idx);
        let seeds = Arc::clone(&seeds);
        let strategies = Arc::clone(&strategies);
        let out = Arc::clone(&out);
        handles.push(thread::spawn(move || {
            let rules = Rc::new(Ruleset::jstris_180());
            let mut engines: Vec<(Strategy, Engine)> = strategies
                .iter()
                .map(|&s| (s, Engine::new(s).expect("engine init")))
                .collect();
            let mut local = Vec::new();
            loop {
                let idx = next_idx.fetch_add(1, Ordering::Relaxed);
                if idx >= seeds.len() {
                    break;
                }
                let seed = seeds[idx];
                for (strat, eng) in engines.iter_mut() {
                    local.push(run_one(eng, *strat, seed, &rules));
                }
            }
            out.lock().unwrap().extend(local);
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
    let stdout = io::stdout();
    let mut lock = stdout.lock();
    for line in out.lock().unwrap().iter() {
        writeln!(lock, "{}", line).unwrap();
    }
}

//! 4-way paired blind 100L benchmark: stock vs funnel_256_48_f24 vs funnel_192_48_f24 vs w128_last48_f24.

use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::json;
use std::{
    convert::TryInto,
    fs::{File, OpenOptions},
    io::{BufRead, BufReader, Write},
    rc::Rc,
    time::Instant,
};

fn fnv1a(mut h: u64, bytes: &[u8]) -> u64 {
    for &b in bytes {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

fn input_byte(inp: Input) -> u8 {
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

struct Arm {
    name: &'static str,
    width: usize,
    funnel_end: usize,
    last_w: usize,
    final_n: usize,
}

fn run_one(seed: u64, rules: &Rc<Ruleset>, arm: &Arm) -> serde_json::Value {
    std::env::remove_var("KITE_PREFIX_W");
    std::env::set_var("KITE_WIDTH", arm.width.to_string());
    std::env::set_var("KITE_FUNNEL_END", arm.funnel_end.to_string());
    std::env::set_var("KITE_LAST_W", arm.last_w.to_string());
    std::env::set_var("KITE_FINAL", arm.final_n.to_string());

    let mut engine = Engine::new(Strategy::WideV2).expect("engine init");
    engine.sample(4, 4);
    engine.learn();

    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut remaining: u16 = 100;
    let mut locked: u16 = 0;
    let mut total_us: u64 = 0;
    let mut mid_us: u64 = 0;
    let mut mid_locks: u32 = 0;
    let mut slow_250_all: u32 = 0;
    let mut slow_250_mid: u32 = 0;
    let mut hash: u64 = 0xcbf29ce484222325;

    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        if locked == 500 {
            break "cap500";
        }
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let obs = Observation {
            current: st.current_piece_type().expect("missing piece"),
            next: st.next().try_into().expect("5 previews"),
            hold: st.held(),
            garbage_rows: st.garbage_rows() as u16,
            remaining,
            locked,
            rows,
        };
        let t0 = Instant::now();
        let decision = engine.decide(&obs, None).expect("decide");
        let dt_us = t0.elapsed().as_micros() as u64;
        total_us += dt_us;
        if dt_us > 250_000 {
            slow_250_all += 1;
        }
        if remaining > 12 {
            mid_us += dt_us;
            mid_locks += 1;
            if dt_us > 250_000 {
                slow_250_mid += 1;
            }
        }
        match decision {
            Decision::Play { mut inputs, .. } => {
                let mut buf = [0u8; 32];
                let len = inputs.len().min(31);
                for (k, &inp) in inputs.iter().take(len).enumerate() {
                    buf[k] = input_byte(inp);
                }
                buf[len] = b'\n';
                hash = fnv1a(hash, &buf[..=len]);

                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                let dug = st.hard_drop().1 as u16;
                remaining = remaining.saturating_sub(dug);
                locked += 1;
            }
            Decision::NoMove => break "no_move",
            Decision::Stop { .. } => break "stop",
        }
    };
    json!({
        "seed": seed,
        "arm": arm.name,
        "status": status,
        "pieces": locked,
        "remaining": remaining,
        "mean_ms": (total_us as f64) / (locked.max(1) as f64) / 1000.0,
        "mid_mean_ms": (mid_us as f64) / (mid_locks.max(1) as f64) / 1000.0,
        "mid_locks": mid_locks,
        "slow_250_all": slow_250_all,
        "slow_250_mid": slow_250_mid,
        "paths_hash": format!("{:016x}", hash),
    })
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 5 {
        eprintln!("Usage: funnel_blind_bench <seeds_file> <start_idx> <count> <out_jsonl>");
        std::process::exit(2);
    }
    let seeds_file = &args[1];
    let start_idx: usize = args[2].parse().expect("start_idx");
    let count: usize = args[3].parse().expect("count");
    let out_path = &args[4];

    let seeds: Vec<u64> = BufReader::new(File::open(seeds_file).expect("open seeds"))
        .lines()
        .filter_map(|l| l.ok())
        .map(|l| l.trim().to_string())
        .filter(|l| !l.is_empty() && !l.starts_with('#'))
        .map(|l| l.parse::<u64>().expect("parse seed"))
        .collect();

    let arms = [
        Arm { name: "stock",            width: 256, funnel_end:  0, last_w:  0, final_n: 64 },
        Arm { name: "funnel_256_48",    width: 256, funnel_end: 48, last_w:  0, final_n: 24 },
        Arm { name: "funnel_192_48",    width: 192, funnel_end: 48, last_w:  0, final_n: 24 },
        Arm { name: "w128_last48",      width: 128, funnel_end:  0, last_w: 48, final_n: 24 },
    ];

    let end_idx = (start_idx + count).min(seeds.len());
    let rules = Rc::new(Ruleset::jstris_180());
    let mut out = OpenOptions::new()
        .create(true)
        .append(true)
        .open(out_path)
        .expect("open out");

    let t_all = Instant::now();
    for idx in start_idx..end_idx {
        let seed = seeds[idx];
        for arm in &arms {
            let rec = run_one(seed, &rules, arm);
            writeln!(out, "{}", rec).expect("write");
            out.flush().expect("flush");
            eprintln!(
                "[idx={:02}] {:<14} pieces={} mid_ms={:.1} >250={} hash={} ({:.1}s)",
                idx,
                arm.name,
                rec["pieces"],
                rec["mid_mean_ms"].as_f64().unwrap(),
                rec["slow_250_all"],
                &rec["paths_hash"].as_str().unwrap()[..8],
                t_all.elapsed().as_secs_f64()
            );
        }
    }
}

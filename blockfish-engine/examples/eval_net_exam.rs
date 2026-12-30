//! Evaluate custom DENS / DEN8 / COL4 / COL8 leaf networks on the 2,422-board exam,
//! verify shipped parity, or benchmark pure-CPU 4-PPS latency of ColNet inside WideV2 (48w).
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    env, fs,
    io::{self, BufRead, Write},
    rc::Rc,
    time::Instant,
};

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
            Input::Left => { st.move_horizontal(-1); }
            Input::Right => { st.move_horizontal(1); }
            Input::CW => { st.rotate(1); }
            Input::CCW => { st.rotate(-1); }
            Input::Rot180 => { st.rotate(2); }
            Input::SD => { st.sonic_drop(); }
            Input::Hold => { st.hold(); }
            Input::HD => { return st.hard_drop(); }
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
            _ => panic!("unexpected non-play"),
        }
    }
    println!(
        "VERIFY shipped(7846402816084111374) = {} locks, dug={}, top_out={}",
        locks, dug, st.is_top_out()
    );
    assert_eq!(locks, 184, "shipped parity check failed");
    assert_eq!(dug, 100);
    assert!(!st.is_top_out());
}

fn make_dummy_colnet(c: usize, n_blocks: usize, hh: usize) -> Vec<u8> {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"COL8");
    bytes.extend_from_slice(&(c as u32).to_le_bytes());
    bytes.extend_from_slice(&(n_blocks as u32).to_le_bytes());
    bytes.extend_from_slice(&(hh as u32).to_le_bytes());
    let n_floats = 64 * c + 10 * c + 8 * c + 8 * c + 7 * c + 7 * c
        + n_blocks * (5 * c + c + c * c + c)
        + 4 * c * hh + hh + hh + 1;
    let mut rng = 0x5eed_1234_9abc_def0u64;
    for _ in 0..n_floats {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        let f = ((rng & 0xffff) as f32 / 65535.0 - 0.5) * 0.1;
        bytes.extend_from_slice(&f.to_le_bytes());
    }
    bytes
}

fn run_bench_colnet() {
    let rules = Rc::new(Ruleset::jstris_180());
    // Collect 50 midgame observations from shipped game
    let mut eng_ref = Engine::new(Strategy::WideV2).expect("engine");
    eng_ref.sample(4, 4);
    eng_ref.learn();
    let mut st = Stacker::new(rules, Config::jstris_100l(Some(7846402816084111374)));
    let mut obs_list = Vec::new();
    let mut dug = 0u16;
    let mut locks = 0u16;
    let mut ref_ms = Vec::new();
    while dug < 100 && !st.is_top_out() && obs_list.len() < 50 {
        let obs = make_obs(&st, 100, dug, locks);
        let t0 = Instant::now();
        let dec = eng_ref.decide(&obs, None).expect("decide");
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        if locks >= 10 {
            obs_list.push(obs);
            ref_ms.push(ms);
        }
        if let Decision::Play { inputs, .. } = dec {
            let (_, ds) = apply_inputs(&mut st, &inputs);
            dug += ds as u16;
            locks += 1;
        }
    }
    ref_ms.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let ref_mean: f64 = ref_ms.iter().sum::<f64>() / ref_ms.len() as f64;
    println!(
        "BENCH shipped net.bin (50 midgame locks, 4 threads): mean={:.2}ms, p95={:.2}ms, max={:.2}ms",
        ref_mean, ref_ms[47], ref_ms[49]
    );

    for &(c, b, hh) in &[(64usize, 4usize, 64usize), (96, 4, 64)] {
        let bytes = make_dummy_colnet(c, b, hh);
        let mut eng = Engine::new(Strategy::WideV2).expect("engine");
        eng.sample(4, 4);
        eng.set_net_bytes(&bytes);
        let mut ms_list = Vec::with_capacity(obs_list.len());
        for obs in &obs_list {
            let t0 = Instant::now();
            let _ = eng.decide(obs, None).expect("decide");
            ms_list.push(t0.elapsed().as_secs_f64() * 1000.0);
        }
        ms_list.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let mean: f64 = ms_list.iter().sum::<f64>() / ms_list.len() as f64;
        println!(
            "BENCH ColNet-8H (C={}, B={}, H={}, {:.1} KB): mean={:.2}ms, p95={:.2}ms, max={:.2}ms",
            c, b, hh, bytes.len() as f64 / 1024.0, mean, ms_list[47], ms_list[49]
        );
    }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }
    if args.iter().any(|a| a == "--bench-colnet") {
        run_bench_colnet();
        return;
    }
    let is_blend = args.iter().any(|a| a == "--blend");
    let is_diff = args.iter().any(|a| a == "--diff");
    let is_res = args.iter().any(|a| a == "--res");
    let pos: Vec<&String> = args[1..]
        .iter()
        .filter(|a| *a != "--res" && *a != "--diff" && *a != "--blend")
        .collect();

    let mut eng = Engine::new(Strategy::WideV2).expect("WideV2");
    eng.sample(4, 4);
    let arm: String;
    if is_blend {
        let bytes = fs::read(pos[0]).expect("read blend net");
        arm = pos[1].clone();
        eng.learn();
        eng.set_net_weight(0.5);
        eng.add_weighted_net_bytes(&bytes, 0.5);
    } else if is_diff {
        let b_pos = fs::read(pos[0]).expect("read pos net");
        let b_neg = fs::read(pos[1]).expect("read neg net");
        arm = pos[2].clone();
        eng.learn();
        eng.add_weighted_net_bytes(&b_pos, 1.0);
        eng.add_weighted_net_bytes(&b_neg, -1.0);
    } else {
        let bytes = fs::read(pos[0]).expect("read net bytes");
        arm = pos[1].clone();
        if is_res {
            eng.learn();
            eng.add_weighted_net_bytes(&bytes, 1.0);
        } else {
            eng.set_net_bytes(&bytes);
        }
    }

    let stdin = io::stdin();
    let mut out = io::BufWriter::new(io::stdout());
    let mut done = 0usize;
    let mut total_ms = 0.0f64;
    let mut max_ms = 0.0f64;
    let t0_all = Instant::now();

    for line in stdin.lock().lines() {
        let l = line.unwrap();
        if l.is_empty() { continue; }
        let p: Vec<&str> = l.split('\t').collect();
        if !p[2].contains(';') { continue; }
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        let t0 = Instant::now();
        let dec = eng.decide(&o, None).unwrap();
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        total_ms += ms;
        if ms > max_ms { max_ms = ms; }
        writeln!(
            out,
            "{}\t{}\t{}\t{}\t{}\t{}={:.2} {}",
            p[0], p[1], p[2], p[3], p[4], arm, ms,
            serde_json::to_string(&dec).unwrap()
        ).unwrap();
        done += 1;
        if done % 400 == 0 {
            eprintln!(
                "[{}] {}/2422 ({:.1}s, mean={:.1}ms, max={:.1}ms)",
                arm, done, t0_all.elapsed().as_secs_f64(), total_ms / done as f64, max_ms
            );
        }
    }
    out.flush().unwrap();
}

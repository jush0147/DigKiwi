use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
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

fn build_arm(arm: &str, threads: usize) -> Engine {
    let mut eng = Engine::new(Strategy::WideV2).expect("engine");
    eng.sample(4, threads);
    eng.learn();
    match arm {
        "shipped" => {}
        "mp108_g25" => {
            eng.set_mean_patience(108, 0.25, threads);
        }
        "mp108_full" => {
            eng.set_mean_patience(108, 1.0, threads);
        }
        other => panic!("unknown arm: {}", other),
    }
    eng
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }

    let mut seed_file = String::new();
    let mut arms_str = "shipped,mp108_g25".to_string();
    let mut threads = 4usize;
    let mut out_path = String::new();

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--seed-file" => {
                i += 1;
                seed_file = args[i].clone();
            }
            "--arms" => {
                i += 1;
                arms_str = args[i].clone();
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

    let arms: Vec<&str> = arms_str.split(',').collect();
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

    let mut out = BufWriter::new(File::create(&out_path).expect("create out"));
    writeln!(
        out,
        "game_idx,seed,arm,locks,dug,top_out,total_ms,mean_ms,max_ms,grav_viol_strict,grav_viol_safe,mp_trig,mp_sw,locks_d25,locks_d50,locks_d75"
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
            let mut total_ms = 0.0f64;
            let mut max_ms = 0.0f64;
            let mut gv_strict = 0usize;
            let mut gv_safe = 0usize;
            let mut l25 = 0u16;
            let mut l50 = 0u16;
            let mut l75 = 0u16;
            let (t0_trig, t0_sw) = engines[ai].mean_patience_stats();

            while dug < 100 && !st.is_top_out() && locks < 500 {
                let (obs, top_y) = make_obs(&st, 100, dug, locks);
                let fall_rows = (19isize - top_y as isize).max(0) as f64;
                // Strict Jstris natural fall (0.8s/row) + 0.5s lock delay
                let strict_ms = 800.0 * fall_rows + 500.0;
                // Conservative #332 safe margin: 0.625 * 800 * fall_rows - 400ms (min 200ms)
                let safe_ms = (500.0 * fall_rows - 400.0).max(200.0);

                let t0 = Instant::now();
                let dec = engines[ai].decide(&obs, None).expect("decide");
                let ms = t0.elapsed().as_secs_f64() * 1000.0;
                total_ms += ms;
                if ms > max_ms {
                    max_ms = ms;
                }
                if ms > strict_ms {
                    gv_strict += 1;
                }
                if ms > safe_ms {
                    gv_safe += 1;
                }
                match dec {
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
            let (t1_trig, t1_sw) = engines[ai].mean_patience_stats();
            writeln!(
                out,
                "{},{},{},{},{},{},{:.1},{:.1},{:.1},{},{},{},{},{},{},{}",
                gi,
                seed,
                arm,
                locks,
                dug,
                u8::from(st.is_top_out() || dug < 100),
                total_ms,
                total_ms / locks.max(1) as f64,
                max_ms,
                gv_strict,
                gv_safe,
                t1_trig - t0_trig,
                t1_sw - t0_sw,
                l25,
                l50,
                l75
            )
            .unwrap();
        }
        out.flush().unwrap();
        eprintln!(
            "Completed {}/{} games ({:.1}s elapsed)",
            gi + 1,
            seeds.len(),
            t0_all.elapsed().as_secs_f64()
        );
    }
}

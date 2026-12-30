use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    env,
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

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.iter().any(|a| a == "--verify") {
        run_verify();
        return;
    }

    let arm = args.get(1).expect("arm name").as_str();
    let skip: usize = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(0);
    let take: usize = args.get(3).and_then(|s| s.parse().ok()).unwrap_or(usize::MAX);

    let mut eng = Engine::new(Strategy::WideV2).expect("WideV2");
    eng.sample(4, 4);
    eng.learn();
    match arm {
        "shipped" => {}
        "narrow_half" => {
            eng.set_beam_override(Some((384, 128)));
            eng.set_final_net(Some(32));
        }
        "final_256" => {
            eng.set_final_net(Some(256));
        }
        "wide_2x" => {
            eng.set_beam_override(Some((1536, 512)));
            eng.set_final_net(Some(128));
        }
        other => panic!("unknown arm: {}", other),
    }

    let stdin = io::stdin();
    let mut out = io::BufWriter::new(io::stdout());
    let mut seen = 0usize;
    let mut done = 0usize;
    let mut total_ms = 0.0f64;
    let mut max_ms = 0.0f64;
    let t0_all = Instant::now();

    for line in stdin.lock().lines() {
        let l = line.unwrap();
        if l.is_empty() {
            continue;
        }
        let p: Vec<&str> = l.split('\t').collect();
        if !p[2].contains(';') {
            continue;
        }
        if seen < skip {
            seen += 1;
            continue;
        }
        seen += 1;
        let o: Observation = serde_json::from_str(p[3]).unwrap();
        let t0 = Instant::now();
        let dec = eng.decide(&o, None).unwrap();
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        total_ms += ms;
        if ms > max_ms {
            max_ms = ms;
        }
        writeln!(
            out,
            "{}\t{}\t{}\t{}\t{}\t{}={:.2} {}",
            p[0],
            p[1],
            p[2],
            p[3],
            p[4],
            arm,
            ms,
            serde_json::to_string(&dec).unwrap()
        )
        .unwrap();
        done += 1;
        if done % 200 == 0 || done == take {
            eprintln!(
                "[{}] {}/{} ({:.1}s elapsed, mean={:.1}ms, max={:.1}ms)",
                arm,
                done,
                take.min(2422),
                t0_all.elapsed().as_secs_f64(),
                total_ms / done as f64,
                max_ms
            );
        }
        if done >= take {
            break;
        }
    }
    out.flush().unwrap();
}

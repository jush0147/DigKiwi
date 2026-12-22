//! Collects real 100L trajectories (wide_v2 / kite) for offline leaf-evaluator
//! training and holdout diagnostics. Writes compact CSV to stdout or --out.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        fast::{color_to_idx, FastBoard},
        stock_predict,
    },
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{
    convert::{TryFrom, TryInto},
    fs::File,
    io::{BufWriter, Write},
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::Instant,
};

struct StepRec {
    t: u16,
    rem: u16,
    g: u8,
    cap: u64,
    hand: u8,
    has_hold: u8,
    h_cols: [u8; 4],
    bag_mask: u8,
    stock_pred: i32,
}

fn run_game(seed: u64, strategy: Strategy, policy_id: u8) -> Vec<String> {
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = true;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut engine = Engine::new(strategy).expect("engine");
    let mut remaining = 100u16;
    let mut locked = 0u16;
    let mut steps = Vec::with_capacity(220);

    let finished = loop {
        if st.is_top_out() || locked >= 320 {
            break false;
        }
        if remaining == 0 {
            break true;
        }
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let obs = Observation {
            current: st.current_piece_type().unwrap(),
            next: st.next().try_into().unwrap(),
            hold: st.held(),
            garbage_rows: st.garbage_rows() as u16,
            remaining,
            locked,
            rows,
        };
        let bag_mask = obs.bag_mask().unwrap_or(127);
        // Extract exact compact cap and visible holes as seen by kite.rs.
        let g = obs.garbage_rows as usize;
        let mut matrix = blockfish::BasicMatrix::with_cols(10);
        for (r, &bits) in obs.rows.iter().enumerate() {
            for c in 0..10 {
                if bits & (1 << c) != 0 {
                    matrix.set((r as u16, c));
                }
            }
        }
        let fb = FastBoard::from_basic_matrix(&matrix, g as u16);
        if fb.rows as usize <= g + 6 {
            let mut cap = 0u64;
            for y in (g..fb.rows as usize).rev() {
                cap = (cap << 10) | (fb.data[y] as u64 & 1023);
            }
            let mut holes = [0u64; 20];
            let mut h_cols = [255u8; 4];
            for d in 0..g {
                holes[d] = (!fb.data[g - 1 - d]) as u64 & 1023;
                if d < 4 {
                    h_cols[d] = holes[d].trailing_zeros() as u8;
                }
            }
            let has_hold = obs.hold.is_some() as u8;
            let hand_char = obs.hold.unwrap_or(obs.current);
            let hand = color_to_idx(blockfish::Color::try_from(hand_char).unwrap()) as u8;
            let stock_pred = stock_predict(cap, hand, &holes);
            steps.push(StepRec {
                t: locked,
                rem: remaining,
                g: g as u8,
                cap,
                hand,
                has_hold,
                h_cols,
                bag_mask,
                stock_pred,
            });
        }

        match engine.decide(&obs, None).expect("decide") {
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                remaining -= st.hard_drop().1 as u16;
                locked += 1;
            }
            _ => break false,
        }
    };

    if !finished {
        return vec![];
    }
    let total_locks = locked;
    // Build fast lookup from lock t -> (rem, stock_pred)
    let mut by_t: Vec<Option<(u16, i32)>> = vec![None; (total_locks as usize) + 1];
    for s in &steps {
        by_t[s.t as usize] = Some((s.rem, s.stock_pred));
    }
    by_t[total_locks as usize] = Some((0, 0));

    let mut lines = Vec::with_capacity(steps.len());
    for s in &steps {
        let rem_locks = total_locks - s.t;
        let t12 = ((s.t as usize) + 12).min(total_locks as usize);
        let t16 = ((s.t as usize) + 16).min(total_locks as usize);
        let (rem12, pred12) = by_t[t12].unwrap_or((s.rem, s.stock_pred));
        let (rem16, pred16) = by_t[t16].unwrap_or((s.rem, s.stock_pred));
        let dig12 = s.rem.saturating_sub(rem12);
        let dig16 = s.rem.saturating_sub(rem16);
        lines.push(format!(
            "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
            seed,
            policy_id,
            s.t,
            s.rem,
            s.g,
            s.cap,
            s.hand,
            s.has_hold,
            s.h_cols[0],
            s.h_cols[1],
            s.h_cols[2],
            s.h_cols[3],
            s.bag_mask,
            s.stock_pred,
            rem_locks,
            dig12,
            pred12,
            dig16,
            pred16
        ));
    }
    lines
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut policy = "wide_v2".to_string();
    let mut start_seed = 10001u64;
    let mut count = 128usize;
    let mut threads = 4usize;
    let mut out_path = "/tmp/v2_eval_data.csv".to_string();
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--policy" => {
                i += 1;
                policy = args[i].clone();
            }
            "--start-seed" => {
                i += 1;
                start_seed = args[i].parse().unwrap();
            }
            "--count" => {
                i += 1;
                count = args[i].parse().unwrap();
            }
            "--threads" => {
                i += 1;
                threads = args[i].parse().unwrap();
            }
            "--out" => {
                i += 1;
                out_path = args[i].clone();
            }
            _ => panic!("unknown arg: {}", args[i]),
        }
        i += 1;
    }

    let (strategy, policy_id) = match policy.as_str() {
        "wide_v2" => (Strategy::WideV2, 0u8),
        "kite" => (Strategy::Kite, 1u8),
        _ => panic!("unsupported policy: {}", policy),
    };

    let t0 = Instant::now();
    let next_idx = Arc::new(AtomicUsize::new(0));
    let out_file = Arc::new(Mutex::new(BufWriter::new(
        File::create(&out_path).expect("create out"),
    )));
    {
        let mut f = out_file.lock().unwrap();
        writeln!(
            f,
            "seed,policy,t,rem,g,cap,hand,has_hold,h0,h1,h2,h3,bag_mask,stock_pred,rem_locks,dig12,pred12,dig16,pred16"
        )
        .unwrap();
    }
    let total_rows = Arc::new(AtomicUsize::new(0));
    let total_games = Arc::new(AtomicUsize::new(0));

    let mut handles = Vec::new();
    for _ in 0..threads {
        let next_idx = Arc::clone(&next_idx);
        let out_file = Arc::clone(&out_file);
        let total_rows = Arc::clone(&total_rows);
        let total_games = Arc::clone(&total_games);
        handles.push(thread::spawn(move || loop {
            let idx = next_idx.fetch_add(1, Ordering::Relaxed);
            if idx >= count {
                break;
            }
            let seed = start_seed + idx as u64;
            let lines = run_game(seed, strategy, policy_id);
            if !lines.is_empty() {
                total_rows.fetch_add(lines.len(), Ordering::Relaxed);
                total_games.fetch_add(1, Ordering::Relaxed);
                let mut f = out_file.lock().unwrap();
                for l in lines {
                    writeln!(f, "{}", l).unwrap();
                }
            }
        }));
    }
    for h in handles {
        h.join().unwrap();
    }
    out_file.lock().unwrap().flush().unwrap();
    println!(
        "Collected {} games ({} rows) for {} in {:.1}s -> {}",
        total_games.load(Ordering::Relaxed),
        total_rows.load(Ordering::Relaxed),
        policy,
        t0.elapsed().as_secs_f64(),
        out_path
    );
}

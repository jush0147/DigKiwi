use block_stacker::{Config, Ruleset, Stacker};
use blockfish::ai::kite::ReuseMode;
use blockfish::decision::{Decision, Engine, Observation, Strategy};
use blockfish::{Input, StackerExt};
use std::convert::TryInto;
use std::env;
use std::fs::File;
use std::io::{BufRead, BufReader, Write};
use std::time::Instant;

struct RunResult {
    status: &'static str,
    pieces: u16,
    decisions: Vec<Decision>,
    decision_us: Vec<u64>,
    total_us: u64,
    d1_hits: u64,
    d1_total: u64,
}

fn run_closed_loop(engine: &mut Engine, seed: u64, mode: ReuseMode) -> RunResult {
    engine.set_reuse_mode(mode);
    let mut cfg = Config::jstris_100l(Some(seed));
    cfg.jstris_first_bag = true;
    let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
    let mut remaining = 100u16;
    let mut locked = 0u16;
    let mut decisions = Vec::with_capacity(210);
    let mut decision_us = Vec::with_capacity(210);
    let mut total_us = 0u64;

    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        let mut rows = [0u16; 20];
        for ((i, j), _) in st.matrix() {
            rows[i as usize] |= 1 << j;
        }
        let obs = Observation {
            current: st.current_piece_type().expect("active piece"),
            next: st.next().try_into().expect("5 next"),
            hold: st.held(),
            garbage_rows: st.garbage_rows() as u16,
            remaining,
            locked,
            rows,
        };
        let t0 = Instant::now();
        let dec = engine.decide(&obs, None).expect("decide");
        let dt = t0.elapsed().as_micros() as u64;
        total_us += dt;
        decision_us.push(dt);
        decisions.push(dec.clone());
        match dec {
            Decision::Stop { .. } => break "stop",
            Decision::NoMove => break "no_move",
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                remaining -= st.hard_drop().1 as u16;
                locked += 1;
            }
        }
    };
    let prof = engine.reuse_profile().unwrap();
    RunResult {
        status,
        pieces: locked,
        decisions,
        decision_us,
        total_us,
        d1_hits: prof.d1_world_hits,
        d1_total: prof.d1_world_total,
    }
}

fn pct(v: &mut Vec<u64>, p: f64) -> u64 {
    v.sort_unstable();
    if v.is_empty() { 0 } else { v[((v.len() - 1) as f64 * p) as usize] }
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() != 5 {
        eprintln!("Usage: blind_wide_reuse <seeds.txt> <start_idx> <end_idx> <out.csv>");
        std::process::exit(1);
    }
    let seeds_path = &args[1];
    let start_idx: usize = args[2].parse().unwrap();
    let end_idx: usize = args[3].parse().unwrap();
    let out_csv = &args[4];

    let reader = BufReader::new(File::open(seeds_path).expect("open seeds"));
    let seeds: Vec<u64> = reader
        .lines()
        .map(|l| l.unwrap())
        .filter(|l| !l.trim().is_empty() && !l.starts_with('#'))
        .map(|l| l.trim().parse::<u64>().unwrap())
        .collect();

    let mut engine = Engine::new(Strategy::WideV2).unwrap();
    let mut csv = File::create(out_csv).expect("create csv");
    writeln!(
        csv,
        "idx,seed,none_status,none_pieces,none_us,none_p50,none_p99,wd1_status,wd1_pieces,wd1_us,wd1_p50,wd1_p99,wd1_exact_match,wd1_first_div,wd1_hits,wd1_total,sd1_status,sd1_pieces,sd1_us,sd1_p50,sd1_p99,sd1_exact_match,sd1_first_div,sd1_hits,sd1_total"
    ).unwrap();

    for idx in start_idx..end_idx.min(seeds.len()) {
        let seed = seeds[idx];
        // Balanced Latin-square order rotation across seeds to eliminate order bias
        let order = match idx % 3 {
            0 => [ReuseMode::None, ReuseMode::WorldD1, ReuseMode::SplitD1],
            1 => [ReuseMode::WorldD1, ReuseMode::SplitD1, ReuseMode::None],
            _ => [ReuseMode::SplitD1, ReuseMode::None, ReuseMode::WorldD1],
        };
        let mut res_none = None;
        let mut res_wd1 = None;
        let mut res_sd1 = None;
        for m in order {
            let r = run_closed_loop(&mut engine, seed, m);
            match m {
                ReuseMode::None => res_none = Some(r),
                ReuseMode::WorldD1 => res_wd1 = Some(r),
                ReuseMode::SplitD1 => res_sd1 = Some(r),
                _ => unreachable!(),
            }
        }
        let mut rn = res_none.unwrap();
        let mut rw = res_wd1.unwrap();
        let mut rs = res_sd1.unwrap();

        let cmp_traj = |a: &[Decision], b: &[Decision]| -> (bool, i32) {
            let n = a.len().min(b.len());
            for i in 0..n {
                if a[i] != b[i] {
                    return (false, i as i32);
                }
            }
            if a.len() != b.len() {
                (false, n as i32)
            } else {
                (true, -1)
            }
        };
        let (wd1_eq, wd1_div) = cmp_traj(&rn.decisions, &rw.decisions);
        let (sd1_eq, sd1_div) = cmp_traj(&rn.decisions, &rs.decisions);

        writeln!(
            csv,
            "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
            idx, seed,
            rn.status, rn.pieces, rn.total_us, pct(&mut rn.decision_us, 0.50), pct(&mut rn.decision_us, 0.99),
            rw.status, rw.pieces, rw.total_us, pct(&mut rw.decision_us, 0.50), pct(&mut rw.decision_us, 0.99),
            usize::from(wd1_eq), wd1_div, rw.d1_hits, rw.d1_total,
            rs.status, rs.pieces, rs.total_us, pct(&mut rs.decision_us, 0.50), pct(&mut rs.decision_us, 0.99),
            usize::from(sd1_eq), sd1_div, rs.d1_hits, rs.d1_total,
        ).unwrap();
        csv.flush().unwrap();
    }
}

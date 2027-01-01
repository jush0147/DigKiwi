//! Audit of skipping `steady` trials during opening locks (`min_locked = 12 / 20`) for 4 PPS record-hunting.
//! Usage:
//!   opening_skip_audit --verify
//!   THREADS=1 opening_skip_audit --leave 165 4.0 5.0 arm1 arm2 ... < seeds
//!   THREADS=1 opening_skip_audit --full arm1 arm2 ... < seeds
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, SteadySpend, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc, time::Instant};

fn observe(st: &Stacker, dug: u16, locked: u16) -> Observation {
    let mut rows = [0u16; 20];
    for ((i, j), _) in st.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation {
        current: st.current_piece_type().unwrap(),
        next: st.next().try_into().unwrap(),
        hold: st.held(),
        garbage_rows: st.garbage_rows() as u16,
        remaining: 100 - dug,
        locked,
        rows,
    }
}

fn make_engine(arm: &str, threads: usize, leave_cfg: Option<(u16, f64, f64)>) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, threads);
    e.learn();
    match arm {
        "plain" => (),
        "skip0_c36" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { cap: 36, min_locked: 0, threads, ..SteadySpend::CHEAP });
        }
        "skip12_c36" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { cap: 36, min_locked: 12, threads, ..SteadySpend::CHEAP });
        }
        "skip20_c36" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { cap: 36, min_locked: 20, threads, ..SteadySpend::CHEAP });
        }
        "skip0_100ms" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { ms: 100, min_locked: 0, threads, ..SteadySpend::CHEAP });
        }
        "skip12_100ms" => {
            e.even();
            e.fill();
            e.steady(SteadySpend { ms: 100, min_locked: 12, threads, ..SteadySpend::CHEAP });
        }
        other => panic!("unknown arm: {}", other),
    }
    if let Some((target, pps, every)) = leave_cfg {
        e.leave(target, pps, every);
    }
    e
}

struct GameOut {
    status: &'static str,
    locks: u16,
    dug: u16,
    secs: f64,
    open12_secs: f64,
    worst_ms: f64,
    over250: u32,
    plays: u64,
    open12_plays: u64,
    hash: u64,
}

fn play_one(
    rules: &Rc<Ruleset>,
    arm: &str,
    seed: u64,
    threads: usize,
    leave_cfg: Option<(u16, f64, f64)>,
) -> GameOut {
    let mut e = make_engine(arm, threads, leave_cfg);
    let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let (mut dug, mut locks, mut secs, mut open12_secs, mut worst, mut over, mut hash) =
        (0u16, 0u16, 0f64, 0f64, 0f64, 0u32, 0xcbf29ce484222325u64);
    let mut open12_plays = 0u64;
    let mut status = "done";

    while dug < 100 {
        let o = observe(&st, dug, locks);
        let t0 = Instant::now();
        let d = e.decide(&o, None);
        let dt = t0.elapsed().as_secs_f64();
        secs += dt;
        if locks < 12 {
            open12_secs += dt;
            open12_plays = e.steady_plays();
        }
        worst = worst.max(dt);
        over += (dt > 0.25) as u32;
        match d {
            Ok(Decision::Play { mut inputs, piece, row, column, rotation }) => {
                for b in [piece as u8, row as u8, column as u8, rotation] {
                    hash = (hash ^ b as u64).wrapping_mul(0x100000001b3);
                }
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                locks += 1;
                if dug < 100 && st.is_top_out() {
                    status = "topout";
                    break;
                }
            }
            Ok(Decision::Leave { .. }) | Ok(Decision::Stop { .. }) => {
                status = "left";
                break;
            }
            _ => {
                status = "topout";
                break;
            }
        }
    }
    GameOut {
        status,
        locks,
        dug,
        secs,
        open12_secs,
        worst_ms: worst * 1000.0,
        over250: over,
        plays: e.steady_plays(),
        open12_plays,
        hash,
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let rules = Rc::new(Ruleset::jstris_180());
    if args.first().map(|s| s.as_str()) == Some("--verify") {
        let g = play_one(&rules, "plain", 7846402816084111374, 4, None);
        println!(
            "VERIFY plain(7846402816084111374) = {} locks (status={}, hash={:016x})",
            g.locks, g.status, g.hash
        );
        assert_eq!(g.locks, 184);
        assert_eq!(g.status, "done");
        let g1 = play_one(&rules, "skip12_c36", 101, 1, None);
        let g4 = play_one(&rules, "skip12_c36", 101, 4, None);
        println!(
            "VERIFY skip12_c36(101): 1t={} ({} plays, open12={}, {:016x}), 4t={} ({} plays, open12={}, {:016x})",
            g1.locks, g1.plays, g1.open12_plays, g1.hash, g4.locks, g4.plays, g4.open12_plays, g4.hash
        );
        assert_eq!((g1.locks, g1.plays, g1.hash), (g4.locks, g4.plays, g4.hash));
        assert_eq!(g1.open12_plays, 0);
        return;
    }
    let threads: usize = std::env::var("THREADS").map_or(4, |x| x.parse().unwrap());
    let (leave_cfg, arms): (Option<(u16, f64, f64)>, &[String]) = match args[0].as_str() {
        "--leave" => {
            let target: u16 = args[1].parse().unwrap();
            let pps: f64 = args[2].parse().unwrap();
            let every: f64 = args[3].parse().unwrap();
            (Some((target, pps, every)), &args[4..])
        }
        "--full" => (None, &args[1..]),
        other => panic!("unknown mode: {}", other),
    };
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let seed: u64 = trimmed.parse().unwrap();
        for arm in arms {
            let g = play_one(&rules, arm, seed, threads, leave_cfg);
            println!(
                "{},{},{},{},{},{:.3},{:.3},{:.0},{},{},{},{:016x}",
                arm,
                seed,
                g.status,
                g.locks,
                g.dug,
                g.secs,
                g.open12_secs,
                g.worst_ms,
                g.over250,
                g.plays,
                g.open12_plays,
                g.hash
            );
        }
    }
}

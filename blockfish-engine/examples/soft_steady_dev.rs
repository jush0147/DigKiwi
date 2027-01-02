//! Dev-only offline calibration and 4-PPS latency benchmark for SOFT + Steady fusion.
//!
//! Modes:
//!   soft_steady_dev --wishes [THREADS=4] [STRIDE=8] < dev_seeds
//!     Replays WideV2 (even+fill+learn) on dev seeds (identical trajectory to cal_boards_422.tsv.gz),
//!     and for each sampled board outputs candidate wishes under 48w_wide, 96w_funnel, and 192w_funnel,
//!     matched by exact (cap, hand, dig) to the 48w_wide candidate list (up to FAN=6 within 1.0 row).
//!
//!   soft_steady_dev --latency [THREADS=4] < dev_seeds
//!     Runs exclusive-CPU full 100L games on dev seeds measuring ms/lock, p95, p99, max_ms, and >250ms
//!     for allin, soft_only_96, soft_steady_96, soft_steady_48, and soft_steady_192 (both line=999 and line=177).
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{wish_mean_price, Decision, Engine, Observation, SoftRule, SteadySpend, Strategy, COEF_135},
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

fn run_wishes(seeds: &[u64], threads: usize, stride: u16) {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut driver = Engine::new(Strategy::WideV2).unwrap();
    driver.sample(4, threads);
    driver.learn();
    driver.even();
    driver.fill();

    let mut probe = Engine::new(Strategy::WideV2).unwrap();
    probe.sample(4, threads);
    probe.learn();
    probe.even();
    probe.fill();

    let mut t48 = 0.0;
    let mut t96 = 0.0;
    let mut t192 = 0.0;
    let mut boards = 0usize;

    for &seed in seeds {
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks) = (0u16, 0u16);
        while dug < 100 {
            let o = observe(&st, dug, locks);
            let Ok(Decision::Play { mut inputs, .. }) = driver.decide(&o, None) else {
                break;
            };
            if locks >= 12 && o.remaining >= 18 && locks % stride == 0 {
                let t0 = Instant::now();
                let w48 = probe.probe_wishes(&o, 4, false);
                t48 += t0.elapsed().as_secs_f64();

                let t1 = Instant::now();
                let w96 = probe.probe_wishes(&o, 8, true);
                t96 += t1.elapsed().as_secs_f64();

                let t2 = Instant::now();
                let w192 = probe.probe_wishes(&o, 16, true);
                t192 += t2.elapsed().as_secs_f64();

                if let (Some(c48), Some(c96), Some(c192)) = (w48, w96, w192) {
                    // Take exact FAN=6 candidates within 1.0 row from 48w_wide (matching cal_boards_422.tsv.gz)
                    let base: Vec<_> = c48.iter().take_while(|x| x.3 <= 1.0).take(6).collect();
                    if base.len() >= 2 {
                        boards += 1;
                        let fmt_mode = |list: &[(u64, u8, bool, f64, Vec<i32>)]| -> String {
                            let mut parts = Vec::with_capacity(base.len());
                            for b in &base {
                                if let Some(hit) = list.iter().find(|x| (x.0, x.1, x.2) == (b.0, b.1, b.2)) {
                                    let (m135, p135) = wish_mean_price(&hit.4, 1.35);
                                    let (m167, p167) = wish_mean_price(&hit.4, 1.67);
                                    parts.push(format!("{:.4},{:.4},{:.4},{:.4},{:.4}", hit.3, m135, p135, m167, p167));
                                } else {
                                    parts.push("NA".to_string());
                                }
                            }
                            parts.join(";")
                        };
                        println!(
                            "{}\t{}\t{}\t{}\t{}\t{}\t{}",
                            seed,
                            locks,
                            o.remaining,
                            o.garbage_rows,
                            fmt_mode(&c48),
                            fmt_mode(&c96),
                            fmt_mode(&c192),
                        );
                    }
                }
            }
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            dug += st.hard_drop().1 as u16;
            locks += 1;
            if dug < 100 && st.is_top_out() {
                break;
            }
        }
    }
    eprintln!(
        "DONE {} boards (threads={}): 48w_wide={:.1}ms, 96w_funnel={:.1}ms, 192w_funnel={:.1}ms",
        boards,
        threads,
        1000.0 * t48 / boards.max(1) as f64,
        1000.0 * t96 / boards.max(1) as f64,
        1000.0 * t192 / boards.max(1) as f64,
    );
}

fn make_arm(name: &str, threads: usize) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, threads);
    e.learn();
    e.even();
    e.fill();
    e.aim(165);
    let spend = SteadySpend { ms: 0, threads, ..SteadySpend::CHEAP };
    let spend_c36 = SteadySpend { cap: 36, ms: 0, threads, ..SteadySpend::CHEAP };
    match name {
        "allin" => e.steady(spend),
        "allin_c36" => e.steady(spend_c36),
        "soft_only_96_all" => {
            e.steady(spend);
            e.soft(SoftRule::soft_only_96(999));
        }
        "soft_only_96_177" => {
            e.steady(spend);
            e.soft(SoftRule::soft_only_96(177));
        }
        "spread_96_s05_c80_all" => {
            e.steady(spend);
            e.soft(SoftRule {
                scale: 0.5,
                pure_spread: true,
                coef: COEF_135,
                ..SoftRule::soft_steady_96(999)
            });
        }
        "spread_96_s05_c36_all" => {
            e.steady(spend_c36);
            e.soft(SoftRule {
                scale: 0.5,
                pure_spread: true,
                coef: COEF_135,
                ..SoftRule::soft_steady_96(999)
            });
        }
        "spread_96_s05_c80_177" => {
            e.steady(spend);
            e.soft(SoftRule {
                scale: 0.5,
                pure_spread: true,
                coef: COEF_135,
                ..SoftRule::soft_steady_96(177)
            });
        }
        "spread_96_s05_c36_177" => {
            e.steady(spend_c36);
            e.soft(SoftRule {
                scale: 0.5,
                pure_spread: true,
                coef: COEF_135,
                ..SoftRule::soft_steady_96(177)
            });
        }
        other => panic!("unknown arm {}", other),
    }
    e
}

fn run_latency(seeds: &[u64], threads: usize) {
    let rules = Rc::new(Ruleset::jstris_180());
    let default_arms = [
        "allin",
        "allin_c36",
        "soft_only_96_all",
        "spread_96_s05_c80_all",
        "spread_96_s05_c36_all",
        "spread_96_s05_c80_177",
    ];
    let arm_list: Vec<String> = match std::env::var("ARMS") {
        Ok(s) => s.split(',').map(|x| x.trim().to_string()).filter(|x| !x.is_empty()).collect(),
        Err(_) => default_arms.iter().map(|s| s.to_string()).collect(),
    };
    println!("arm,games,locks_mean,ms_mean,ms_p95,ms_p99,ms_max,over250,total_locks,soft_calls,soft_sw,steady_plays");
    use std::io::Write;
    let _ = std::io::stdout().flush();
    for arm in &arm_list {
        let mut e = make_arm(arm, threads);
        let mut durs: Vec<f64> = vec![];
        let mut game_locks: Vec<u16> = vec![];
        for &seed in seeds {
            let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
            let (mut dug, mut locks) = (0u16, 0u16);
            while dug < 100 {
                let o = observe(&st, dug, locks);
                let t0 = Instant::now();
                let Ok(Decision::Play { mut inputs, .. }) = e.decide(&o, None) else {
                    break;
                };
                durs.push(t0.elapsed().as_secs_f64() * 1000.0);
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                locks += 1;
                if dug < 100 && st.is_top_out() {
                    break;
                }
            }
            game_locks.push(locks);
        }
        durs.sort_by(|a, b| a.total_cmp(b));
        let n = durs.len();
        let mean_ms = durs.iter().sum::<f64>() / n as f64;
        let p95 = durs[(n * 95 / 100).min(n - 1)];
        let p99 = durs[(n * 99 / 100).min(n - 1)];
        let max_ms = *durs.last().unwrap();
        let over250 = durs.iter().filter(|&&x| x > 250.0).count();
        let mean_locks = game_locks.iter().map(|&x| x as f64).sum::<f64>() / game_locks.len() as f64;
        let (sc, ssw) = e.soft_stats();
        let (_, _, pl) = e.steady_stats();
        println!(
            "{},{},{:.2},{:.1},{:.1},{:.1},{:.1},{},{},{},{},{}",
            arm,
            seeds.len(),
            mean_locks,
            mean_ms,
            p95,
            p99,
            max_ms,
            over250,
            n,
            sc,
            ssw,
            pl,
        );
        let _ = std::io::stdout().flush();
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mode = args.first().map(String::as_str).unwrap_or("--wishes");
    let threads: usize = std::env::var("THREADS").map_or(4, |x| x.parse().unwrap());
    let stride: u16 = std::env::var("STRIDE").map_or(8, |x| x.parse().unwrap());
    let seeds: Vec<u64> = std::io::stdin()
        .lock()
        .lines()
        .filter_map(|l| l.ok())
        .filter_map(|l| l.trim().parse::<u64>().ok())
        .collect();
    match mode {
        "--wishes" => run_wishes(&seeds, threads, stride),
        "--latency" => run_latency(&seeds, threads),
        other => panic!("unknown mode: {}", other),
    }
}

//! cheap_games SPEC.. < seeds     Whole 100L games, public information only, one line a game and player:
//! player, seed, pieces (999 topped out), seconds, longest lock in ms, locks over 250 ms, pieces at 80, 60, 40, 20 and 10 rows remaining, plays, other locks, locks with a choice,
//! hash, rows won by the luck of the reveals while 60 rows or more, 20 or more and fewer remained, reveals that could not be read.
//! SPEC: `plain` (V2 Wide 48 Net), `trial` (the Trial of the console) or MOST:STEP:CAP:LEAST:MS:UNTIL:FROM, with :1 behind it the cheap way. THREADS=n (4). LUCK=0 leaves the luck out. MINUTES=n starts no seed after that; all players finish a seed or none is counted.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{decision::{Decision, Engine, Observation, SteadySpend, Strategy}, Input, StackerExt};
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
fn player(spec: &str, threads: usize) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.sample(4, threads);
    e.learn();
    match spec {
        "plain" => (),
        "trial" => e.set_selective_v2(true),
        _ => {
            let v: Vec<f64> = spec.split(':').map(|x| x.parse().unwrap()).collect();
            e.steady(SteadySpend { most: v[0] as usize, step: v[1] as usize, cap: v[2] as usize, least: v[3], ms: v[4] as u64, threads, until: v[5] as u16, from: v[6] as u16, cheap: v.get(7) == Some(&1.) })
        }
    }
    e
}
fn main() {
    let specs: Vec<String> = std::env::args().skip(1).collect();
    let threads = std::env::var("THREADS").map_or(4, |x| x.parse().unwrap());
    let read = std::env::var("LUCK").as_deref() != Ok("0");
    let (minutes, begin) = (std::env::var("MINUTES").map_or(1e9, |x| x.parse::<f64>().unwrap()), Instant::now());
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        if begin.elapsed().as_secs_f64() > 60. * minutes {
            break;
        }
        for spec in &specs {
            let mut e = player(spec, threads);
            let (mut judge, mut luck, mut missed) = (e.steady_judge(seed ^ 0x5851f42d4c957f2d), [0f64; 3], 0);
            let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
            let (mut dug, mut locks, mut at, mut time, mut worst, mut over, mut hash) = (0u16, 0u16, [0u16; 5], 0f64, 0f64, 0, 0xcbf29ce484222325u64);
            while dug < 100 {
                let (o, t) = (observe(&st, dug, locks), Instant::now());
                let d = e.decide(&o, None);
                let t = t.elapsed().as_secs_f64();
                time += t;
                worst = worst.max(t);
                over += (t > 0.25) as u32;
                let Ok(Decision::Play { mut inputs, piece, row, column, rotation }) = d else {
                    locks = 999;
                    break;
                };
                for b in [piece as u8, row as u8, column as u8, rotation] {
                    hash = (hash ^ b as u64).wrapping_mul(0x100000001b3)
                }
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                let before = st.garbage_rows() as usize;
                let dig = st.hard_drop().1 as u16;
                dug += dig;
                locks += 1;
                for (x, r) in at.iter_mut().zip([80, 60, 40, 20, 10]) {
                    if *x == 0 && 100 - dug <= r {
                        *x = locks
                    }
                }
                if dug < 100 && st.is_top_out() {
                    locks = 999;
                    break;
                }
                if read && dug < 100 {
                    let o = observe(&st, dug, locks);
                    match judge.luck(&o, before - dig as usize) {
                        Some(x) => luck[if o.remaining >= 60 { 0 } else { (o.remaining < 20) as usize + 1 }] += x,
                        None => missed += 1,
                    }
                }
            }
            let c = e.steady_count();
            println!("{spec},{seed},{locks},{time:.2},{:.0},{over},{},{},{},{},{hash:016x},{:.3},{:.3},{:.3},{missed}", 1000. * worst, at.map(|x| x.to_string()).join(","), c[0], c[1], c[2], luck[0], luck[1], luck[2]);
        }
    }
}

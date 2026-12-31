//! cheap_games SPEC.. < seeds     Whole 100L games, public information only, one line a game and player:
//! player, seed, pieces (999 topped out), seconds, longest lock in ms, locks over 250 ms, pieces at 80, 60, 40, 20 and 10 rows remaining, plays, other locks, locks with a choice.
//! SPEC: `plain` (V2 Wide 48 Net), `trial` (the Trial of the console) or MOST:STEP:CAP:LEAST:MS:UNTIL:FROM. THREADS=n (4), HASH=1 adds a hash of all placements.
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
            e.steady(SteadySpend { most: v[0] as usize, step: v[1] as usize, cap: v[2] as usize, least: v[3], ms: v[4] as u64, threads, until: v[5] as u16, from: v[6] as u16 })
        }
    }
    e
}
fn main() {
    let specs: Vec<String> = std::env::args().skip(1).collect();
    let threads = std::env::var("THREADS").map_or(4, |x| x.parse().unwrap());
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        for spec in &specs {
            let mut e = player(spec, threads);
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
                dug += st.hard_drop().1 as u16;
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
            }
            let c = e.steady_count();
            println!("{spec},{seed},{locks},{time:.2},{:.0},{over},{},{},{},{},{hash:016x}", 1000. * worst, at.map(|x| x.to_string()).join(","), c[0], c[1], c[2]);
        }
    }
}

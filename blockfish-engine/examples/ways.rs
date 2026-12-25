//! Whole games of the default player. ways FIRST COUNT THREADS < seeds, prints seed,dug,locks. SOFT=T counts the good ways that a move leaves.
//! TIMES=n imagines n x 12 futures at every lock, 48 without it.
//! Offline simulation. The player sees public information only.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{decision::{Decision, Engine, Observation, Strategy}, Input, StackerExt};
use std::{convert::TryInto, io::BufRead, sync::atomic::{AtomicUsize, Ordering::Relaxed}};

fn main() {
    let a: Vec<usize> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let seeds: Vec<u64> = std::io::stdin().lock().lines().skip(a[0]).take(a[1]).map(|x| x.unwrap().trim().parse().unwrap()).collect();
    let times = std::env::var("TIMES").map_or(4, |x| x.parse().unwrap());
    let next = AtomicUsize::new(0);
    std::thread::scope(|s| {
        for _ in 0..a[2] {
            s.spawn(|| {
                let mut engine = Engine::new(Strategy::WideV2).unwrap();
                engine.sample(times, 1);
                engine.learn();
                while let Some(&seed) = seeds.get(next.fetch_add(1, Relaxed)) {
                    let mut st = Stacker::new(std::rc::Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
                    let (mut dug, mut locks) = (0u16, 0u16);
                    while dug < 100 && locks < 400 {
                        let mut rows = [0u16; 20];
                        for ((i, j), _) in st.matrix() {
                            rows[i as usize] |= 1 << j;
                        }
                        let obs = Observation {
                            current: st.current_piece_type().unwrap(),
                            next: st.next().try_into().unwrap(),
                            hold: st.held(),
                            garbage_rows: st.garbage_rows() as u16,
                            remaining: 100 - dug,
                            locked: locks,
                            rows,
                        };
                        let Decision::Play { mut inputs, .. } = engine.decide(&obs, None).unwrap() else { break };
                        assert_eq!(inputs.pop(), Some(Input::HD));
                        st.run(inputs);
                        dug += st.hard_drop().1 as u16;
                        locks += 1;
                        if dug < 100 && st.is_top_out() { break }
                    }
                    println!("{seed},{dug},{locks}");
                }
            });
        }
    });
}

//! Rows dug every seven locks in ordinary games of the default player, and the lock at which the proof of the
//! console (Bound with Combo) rules out each target. give_up FIRST COUNT THREADS TARGET.. < seeds
//! Offline simulation. The player sees public information only.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{decision::{Bound, Decision, Engine, Observation, Strategy}, Input, StackerExt};
use std::{convert::TryInto, io::BufRead, sync::atomic::{AtomicUsize, Ordering::Relaxed}};

fn main() {
    let a: Vec<usize> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let seeds: Vec<u64> = std::io::stdin().lock().lines().skip(a[0]).take(a[1]).map(|x| x.unwrap().trim().parse().unwrap()).collect();
    let next = AtomicUsize::new(0);
    std::thread::scope(|s| {
        for _ in 0..a[2] {
            s.spawn(|| {
                let mut engine = Engine::new(Strategy::WideV2).unwrap();
                engine.sample(4, 1);
                engine.learn();
                while let Some(&seed) = seeds.get(next.fetch_add(1, Relaxed)) {
                    let mut st = Stacker::new(std::rc::Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
                    let (mut dug, mut locks, mut trail, mut proof) = (0u16, 0u16, vec![], vec![0u16; a.len() - 3]);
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
                        for (p, &t) in proof.iter_mut().zip(&a[3..]) {
                            if *p == 0 && (locks as usize >= t || Bound { target: t as u16 }.should_stop(&obs).unwrap()) {
                                *p = locks
                            }
                        }
                        let Decision::Play { mut inputs, .. } = engine.decide(&obs, None).unwrap() else { break };
                        assert_eq!(inputs.pop(), Some(Input::HD));
                        st.run(inputs);
                        dug += st.hard_drop().1 as u16;
                        locks += 1;
                        if dug < 100 && st.is_top_out() { break }
                        if locks % 7 == 0 && dug < 100 { trail.push(dug) }
                    }
                    let join = |x: &[u16]| x.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" ");
                    println!("{seed},{dug},{locks},{},{}", join(&proof), join(&trail));
                }
            });
        }
    });
}

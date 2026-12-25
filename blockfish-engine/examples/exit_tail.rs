//! How often does an offline player finish 100 rows in few pieces? Counts the lucky end exactly.
//! exit_tail NET WIDTH:CHANCE CUT EVERY FIRST GAMES THREADS
//! The sampled player finishes the last twelve rows for everyone, and that takes most of the time. Taking them
//! costs more than SLACK locks beyond one per row, so a game that is too late for CUT pieces is dropped there, unless it is
//! one of the EVERY-th games, which are always finished and give the mean. The finished games show whether SLACK is safe.
//! Prints game,locks before the last rows,rows left then,pieces for the finished games, and the number of games by locks before the last rows.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{ai::exit::Net, decision::{Decision, Engine, Observation, Strategy}, Input, StackerExt};
use std::{collections::BTreeMap, convert::TryInto, sync::{atomic::{AtomicU64, Ordering::Relaxed}, Arc, Mutex}};

const SLACK: u16 = 3;
fn seed(i: u64) -> u64 {
    let mut z = i.wrapping_add(0x7a11).wrapping_mul(0x9e3779b97f4a7c15);
    z = (z ^ z >> 30).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ z >> 27).wrapping_mul(0x94d049bb133111eb);
    z ^ z >> 31
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let n = |i: usize| a[i].parse::<u64>().unwrap();
    let net = Arc::new(Net::open(&a[0]));
    let (w, c) = a[1].split_once(':').unwrap();
    let (cut, every, first, games) = (n(2) as u16, n(3), n(4), n(5));
    let (next, hist) = (AtomicU64::new(0), Mutex::new(BTreeMap::<u16, u64>::new()));
    let rules = || std::rc::Rc::new(Ruleset::jstris_180());
    std::thread::scope(|s| {
        for _ in 0..n(6) {
            s.spawn(|| {
                let mut engine = Engine::new(Strategy::WideV2).unwrap();
                engine.set_exit(net.clone(), Some((w.parse().unwrap(), c.parse().unwrap())));
                loop {
                    let i = next.fetch_add(1, Relaxed);
                    if i >= games { break }
                    let mut st = Stacker::new(rules(), Config::jstris_100l(Some(seed(first + i))));
                    let (mut dug, mut locks, mut late) = (0u16, 0u16, None);
                    while dug < 100 && locks < 400 {
                        if late.is_none() && dug >= 88 {
                            late = Some((locks, 100 - dug));
                            *hist.lock().unwrap().entry(locks).or_default() += 1;
                            if (first + i) % every != 0 && locks + 100 - dug + SLACK >= cut { break }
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
                    let (l, r) = late.unwrap_or((999, 999));
                    if dug >= 100 {
                        println!("{},{l},{r},{locks}", first + i)
                    } else if late.is_none() || (first + i) % every == 0 || l + r + SLACK < cut {
                        println!("{},{l},{r},999", first + i)
                    }
                }
            });
        }
    });
    for (l, k) in hist.lock().unwrap().iter() {
        println!("all {l} {k}")
    }
}

//! worlds TIMES GAP < seeds   100L games of V2 Wide 48 Net. At one lock in GAP the same board is asked
//! again with 12 x TIMES futures. One line per such lock:
//! seed,lock,remaining,ms before the futures,ms in the futures,lock played|index:bonus ..|credits of a future as index:credit ..|..
//! The games print seed,locks on stderr.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc};

fn observe(st: &Stacker, dug: u16, locked: usize) -> Observation {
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
        locked: locked as u16,
        rows,
    }
}
fn player(times: usize) -> Engine {
    let mut e = Engine::new(Strategy::WideV2).unwrap();
    e.learn();
    e.sample(times, 1);
    e
}
fn main() {
    let a: Vec<usize> = std::env::args().skip(1).map(|x| x.parse().unwrap()).collect();
    let (mut fast, mut full) = (player(4), player(a[0]));
    *full.log() = Some(Default::default());
    *fast.log() = Some(Default::default());
    for seed in std::io::stdin().lock().lines() {
        let seed: u64 = seed.unwrap().trim().parse().unwrap();
        let mut st = Stacker::new(Rc::new(Ruleset::jstris_180()), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks) = (0, 0);
        while dug < 100 && !st.is_top_out() {
            let o = observe(&st, dug, locks);
            let Decision::Play { inputs, piece, row, column, .. } = fast.decide(&o, None).unwrap() else { break };
            if o.remaining > 18 && locks % a[1] == seed as usize % a[1] {
                let quick = fast.log().take().unwrap();
                full.decide(&o, None).unwrap();
                let log = full.log().as_ref().unwrap();
                assert!(quick.credits.iter().zip(&log.credits).all(|(x, y)| x == y), "the first 48 differ");
                let show = |x: &Vec<(u8, i32)>| x.iter().map(|(i, c)| format!("{i}:{c}")).collect::<Vec<_>>().join(" ");
                println!(
                    "{seed},{locks},{},{:.2},{:.2},{piece}{row}/{column}|{}|{}",
                    o.remaining,
                    quick.shared.as_secs_f64() * 1e3,
                    quick.sampled.as_secs_f64() * 1e3,
                    log.locks.iter().map(|(i, b)| format!("{i}:{b}")).collect::<Vec<_>>().join(" "),
                    log.credits.iter().map(show).collect::<Vec<_>>().join("|")
                );
                *fast.log() = Some(quick);
            }
            let mut keys = inputs;
            assert_eq!(keys.pop(), Some(Input::HD));
            st.run(keys);
            dug += st.hard_drop().1 as u16;
            locks += 1;
        }
        eprintln!("{seed},{}", if dug >= 100 { locks } else { 999 });
    }
}

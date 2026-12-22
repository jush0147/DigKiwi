//! Where the luck of a 100L game sits.
//! luck streams < seeds       holes and pieces every game with that seed will meet
//! luck cross STRATEGY SEED BLOCKS   four games per block from two piece orders and two garbage orders
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc};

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
/// Locks used, or 999 after a top out.
fn play(engine: &mut Engine, mut st: Stacker) -> u16 {
    let (mut dug, mut locks) = (0, 0);
    while dug < 100 {
        match engine.decide(&observe(&st, dug, locks), None).unwrap() {
            Decision::Play { mut inputs, .. } => {
                assert_eq!(inputs.pop(), Some(Input::HD));
                st.run(inputs);
                dug += st.hard_drop().1 as u16;
                locks += 1;
                if dug < 100 && st.is_top_out() {
                    return 999;
                }
            }
            _ => return 999,
        }
    }
    locks
}
fn row(st: &Stacker, i: u16) -> u16 {
    (0..10).find(|&j| st.matrix().all(|(at, _)| at != (i, j))).unwrap()
}
/// Holes from the top row down, and pieces in spawn order.
fn streams(rules: &Rc<Ruleset>, seed: u64) -> (Vec<u16>, Vec<char>) {
    let st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
    let mut holes: Vec<u16> = (0..9).rev().map(|i| row(&st, i)).collect();
    holes.extend(st.peek_future_holes(91));
    (holes, st.peek_future_pieces(220))
}
/// Play whole games and compare every visible hole and preview with the claimed streams.
fn check(rules: &Rc<Ruleset>) {
    let mut engine = Engine::new("flux".parse().unwrap()).unwrap();
    for seed in 1..=3 {
        let (holes, pieces) = streams(rules, seed);
        for mut st in [Stacker::new(rules.clone(), Config::jstris_100l(Some(seed))), Stacker::crossed(rules.clone(), seed, seed)] {
            let (mut dug, mut locks) = (0usize, 0usize);
            while dug < 100 {
                let g = st.garbage_rows();
                for i in 0..g {
                    assert_eq!(row(&st, (g - 1 - i) as u16), holes[dug + i]);
                }
                let at = locks + st.held().is_some() as usize;
                assert_eq!(st.current_piece_type().unwrap(), pieces[at]);
                assert_eq!(st.next(), &pieces[at + 1..at + 6]);
                if let Decision::Play { mut inputs, .. } = engine.decide(&observe(&st, dug as u16, locks as u16), None).unwrap() {
                    inputs.pop();
                    st.run(inputs);
                    dug += st.hard_drop().1;
                    locks += 1;
                }
            }
            println!("seed {} done in {} locks, streams agree", seed, locks);
        }
    }
}
fn main() {
    let a: Vec<_> = std::env::args().skip(1).collect();
    let rules = Rc::new(Ruleset::jstris_180());
    if a[0] == "streams" {
        for line in std::io::stdin().lock().lines() {
            let seed: u64 = line.unwrap().parse().unwrap();
            let (holes, pieces) = streams(&rules, seed);
            println!("{},{},{}", seed, holes.iter().map(|h| h.to_string()).collect::<String>(), pieces.iter().collect::<String>());
        }
        return;
    }
    if a[0] == "check" {
        return check(&rules);
    }
    let mut engine = Engine::new(a[1].parse().unwrap()).unwrap();
    let base: u64 = a[2].parse().unwrap();
    let mix = |k: u64| (base ^ k.wrapping_mul(0x9e3779b97f4a7c15)).wrapping_mul(0xbf58476d1ce4e5b9) ^ base.rotate_left(29);
    for block in 0..a[3].parse().unwrap() {
        let s = |k: u64| mix(block * 4 + k + 1);
        let n: Vec<_> = [(0, 2), (0, 3), (1, 2), (1, 3)]
            .iter()
            .map(|&(p, h)| play(&mut engine, Stacker::crossed(rules.clone(), s(p), s(h))).to_string())
            .collect();
        println!("{},{}", block, n.join(","));
    }
}

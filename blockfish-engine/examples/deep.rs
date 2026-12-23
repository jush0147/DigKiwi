//! deep JUDGE TIMES NET REFINE < seeds
//! Real 100L games of V2 Wide with TIMES as many sampled futures. NET adds to its leaf score, and
//! the second part of a large NET scores the best REFINE final boards of each future again, or
//! ranks the boards after every lock when REFINE is `every`. TIMES may be
//! TIMES:BEAMS:FADE:REACH:MARGIN.
//! JUDGE is the net that says how lucky each reveal was. NET may be `none`.
//! seed,locks (999 after a top out),cpu seconds of the player,skipped reveals, then the luck of
//! every reveal as in fair.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        exit::{Judge, Net},
        kite::Knobs,
    },
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{convert::TryInto, io::BufRead, rc::Rc, sync::Arc, time::Instant};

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
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let mut judge = Judge::new(Net::open(&a[0]), 32, 32, 1, 1);
    let net = (a[2] != "none").then(|| Arc::new(Net::open(&a[2])));
    let stock = Knobs::default();
    assert!(stock.worlds == 1 && !stock.even, "unset WORLDS and EVEN");
    let n: Vec<usize> = a[1].split(':').map(|x| x.parse().unwrap()).collect();
    let every = a[3] == "every";
    let knobs = Knobs {
        worlds: n[0],
        beams: *n.get(1).unwrap_or(&1),
        fade: *n.get(2).unwrap_or(&10),
        reach: *n.get(3).unwrap_or(&10),
        margin: *n.get(4).unwrap_or(&1100) as i32,
        refine: if every { 0 } else { a[3].parse().unwrap() },
        every,
        ..stock
    };
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        // A fresh engine per game, so that a game depends on nothing but its seed.
        let mut engine = Engine::new(Strategy::WideV2).unwrap();
        if let Some(net) = &net {
            engine.set_exit(net.clone(), None)
        }
        engine.set_knobs(knobs);
        let mut time = 0.;
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks, mut skipped, mut sum) = (0u16, 0u16, 0, [[0f64; 2]; 6]);
        while dug < 100 {
            let (o, t) = (observe(&st, dug, locks), Instant::now());
            let d = engine.decide(&o, None).unwrap();
            time += t.elapsed().as_secs_f64();
            let Decision::Play { mut inputs, .. } = d else {
                locks = 999;
                break;
            };
            assert_eq!(inputs.pop(), Some(Input::HD));
            st.run(inputs);
            let before = st.garbage_rows();
            let dig = st.hard_drop().1;
            dug += dig as u16;
            locks += 1;
            if dug == 100 {
                break;
            }
            if st.is_top_out() {
                locks = 999;
                break;
            }
            let o = observe(&st, dug, locks);
            match judge.surprise(&o, o.garbage_rows as usize + dig - before) {
                Some(z) => {
                    let slot = [80, 60, 40, 20, 10, 1].iter().position(|&r| o.remaining >= r).unwrap();
                    sum[slot][0] += z[0];
                    sum[slot][1] += z[1];
                }
                None => skipped += 1,
            }
        }
        let v: Vec<_> = sum.iter().flatten().map(|x| format!("{:.3}", x)).collect();
        println!("{},{},{:.1},{},{}", seed, locks, time, skipped, v.join(","));
    }
}

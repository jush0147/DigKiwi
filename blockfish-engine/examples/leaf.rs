//! leaf NET RESIDUAL TIMES PLAYER < seeds
//! Real 100L games of V2 Wide with TIMES as many sampled futures. PLAYER adds to its leaf score:
//! plain nothing, narrow the net of #90, residual 35% of the table of #105.
//! seed,locks (999 after a top out),cpu seconds of the player,skipped reveals, then the luck of
//! every reveal as in fair.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        exit::{Judge, Net},
        kite::Knobs,
        v2_eval::V2_TOTAL_SIZE,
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
    let open = || {
        let net = Net::new(false);
        net.load(&a[0]);
        net
    };
    let mut judge = Judge::new(open(), 32, 32, 1, 1);
    let net = Arc::new(open());
    let v: Vec<i16> = std::fs::read_to_string(&a[1]).unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
    let delta: Box<[i16; V2_TOTAL_SIZE]> = Box::new(v.try_into().unwrap());
    let stock = Knobs::default();
    assert!(stock.worlds == 1 && !stock.even, "unset WORLDS and EVEN");
    let knobs = Knobs { worlds: a[2].parse().unwrap(), ..stock };
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        // A fresh engine per game, so that a game depends on nothing but its seed.
        let mut engine = match a[3].as_str() {
            "plain" | "narrow" => Engine::new(Strategy::WideV2).unwrap(),
            "residual" => Engine::new_v2_eval(delta.clone(), 35, false).unwrap(),
            _ => panic!("unknown player"),
        };
        if a[3] == "narrow" {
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

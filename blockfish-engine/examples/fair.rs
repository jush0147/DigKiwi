//! fair NET WIDTH TRIES STRATEGY [RESIDUAL_WEIGHTS SCALE_PERCENT] < seeds
//! With weights, the player is wide_v2 plus the residual table of #105 at that scale.
//! Real 100L games with the luck of every reveal, summed by how much garbage was left:
//! seed,strategy,locks (999 after a top out),skipped reveals, then pieces and garbage for
//! remaining 80-99, 60-79, 40-59, 20-39, 10-19 and 1-9. In rows, positive is lucky.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        exit::{Judge, Net},
        v2_eval::V2_TOTAL_SIZE,
    },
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
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let net = Net::new(false);
    net.load(&a[0]);
    let mut judge = Judge::new(net, a[1].parse().unwrap(), a[1].parse().unwrap(), a[2].parse().unwrap(), 1);
    let rules = Rc::new(Ruleset::jstris_180());
    let delta = a.get(4).map(|path| {
        let v: Vec<i16> = std::fs::read_to_string(path).unwrap().split_whitespace().map(|x| x.parse().unwrap()).collect();
        Box::new(TryInto::<[i16; V2_TOTAL_SIZE]>::try_into(v).unwrap())
    });
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        // A fresh engine per game, so that a game depends on nothing but its seed.
        let mut engine = match &delta {
            Some(d) => Engine::new_v2_eval(d.clone(), a[5].parse().unwrap(), false).unwrap(),
            None => Engine::new(a[3].parse().unwrap()).unwrap(),
        };
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks, mut skipped, mut sum) = (0u16, 0u16, 0, [[0f64; 2]; 6]);
        while dug < 100 {
            let Decision::Play { mut inputs, .. } = engine.decide(&observe(&st, dug, locks), None).unwrap() else {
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
        println!("{},{},{},{},{}", seed, a[3], locks, skipped, v.join(","));
    }
}

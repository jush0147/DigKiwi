//! game JUDGE PLAYER UNTIL HONEST < seeds     Real 100L games, public information only.
//! PLAYER is NET:TIMES:REFINE, V2 Wide with 12 x TIMES futures. HONEST is NET:WIDTH:AHEAD:THIN[:FINE:GUESS:STOP] as in
//! `honest`, and plays while at least UNTIL rows remain. Prints what `deep` prints.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{
        exit::{
            limit::{Honest, Knobs},
            Judge, Net,
        },
        kite,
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
    let spec = |x: &str| {
        let (net, rest) = x.split_once(':').unwrap();
        (Arc::new(Net::open(net)), rest.split(':').map(|x| x.parse().unwrap()).collect::<Vec<usize>>())
    };
    let mut judge = Judge::new(Net::open(&a[0]), 32, 32, 1, 1);
    let ((net, n), until) = (spec(&a[1]), a[2].parse::<u16>().unwrap());
    let (wise, h) = spec(&a[3]);
    let knobs = kite::Knobs { worlds: n[0], refine: n[1], ..Default::default() };
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        // Fresh players per game, so that a game depends on nothing but its seed.
        let mut engine = Engine::new(Strategy::WideV2).unwrap();
        engine.set_exit(net.clone(), None);
        engine.set_knobs(knobs);
        let mut honest = Honest::new(Knobs { width: 0, fan: 0, eye: h[0], deep: 9, worlds: 0, ahead: h[1], thin: h[2], fee: [1.; 2], trust: 1., pace: 0.535, end: 0., soft: [0.; 2], cap: 0., fine: *h.get(3).unwrap_or(&1), guess: *h.get(4).unwrap_or(&0), stop: h.get(5) == Some(&1) });
        let mut time = 0.;
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks, mut skipped, mut sum) = (0u16, 0u16, 0, [[0f64; 2]; 6]);
        while dug < 100 {
            let (o, t) = (observe(&st, dug, locks), Instant::now());
            let d = if o.remaining >= until { honest.first(&wise, &mut engine, &o) } else { None };
            let d = d.unwrap_or_else(|| engine.decide(&o, None).unwrap());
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

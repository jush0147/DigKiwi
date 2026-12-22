//! ending ROWS ARM.. < seeds
//! Every arm finishes the same real 100L game from the first board with at most ROWS rows left.
//! Stock V2 Wide plays up to there. ARM is NET:TIMES:REFINE:FADE:BEAMS, NET may be `none`; the
//! fields are as in Knobs.
//! seed,locks and rows left at the start, then the locks each arm needs (999 after a top out)
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    ai::{exit::Net, kite::Knobs},
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use std::{collections::HashMap, convert::TryInto, io::BufRead, rc::Rc, sync::Arc};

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
/// Plays until at most `rows` rows are left. False after a top out.
fn play(engine: &mut Engine, st: &mut Stacker, dug: &mut u16, locks: &mut u16, rows: u16) -> bool {
    while 100 - *dug > rows {
        let Decision::Play { mut inputs, .. } = engine.decide(&observe(st, *dug, *locks), None).unwrap() else {
            return false;
        };
        assert_eq!(inputs.pop(), Some(Input::HD));
        st.run(inputs);
        *dug += st.hard_drop().1 as u16;
        *locks += 1;
        if *dug < 100 && st.is_top_out() {
            return false;
        }
    }
    true
}
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let rows: u16 = a[0].parse().unwrap();
    let stock = Knobs::default();
    let mut nets = HashMap::new();
    let arms: Vec<_> = a[1..]
        .iter()
        .map(|x| {
            let f: Vec<_> = x.split(':').collect();
            let n = |i: usize| f[i].parse::<usize>().unwrap();
            let net = nets
                .entry(f[0].to_string())
                .or_insert_with(|| (f[0] != "none").then(|| Arc::new(Net::open(f[0]))))
                .clone();
            (net, Knobs { worlds: n(1), refine: n(2), fade: n(3), beams: n(4), ..stock })
        })
        .collect();
    let rules = Rc::new(Ruleset::jstris_180());
    for line in std::io::stdin().lock().lines() {
        let seed: u64 = line.unwrap().trim().parse().unwrap();
        let mut st = Stacker::new(rules.clone(), Config::jstris_100l(Some(seed)));
        let (mut dug, mut locks) = (0, 0);
        assert!(play(&mut Engine::new(Strategy::WideV2).unwrap(), &mut st, &mut dug, &mut locks, rows));
        let mut out = vec![seed.to_string(), locks.to_string(), (100 - dug).to_string()];
        for (net, knobs) in &arms {
            let mut engine = Engine::new(Strategy::WideV2).unwrap();
            if let Some(net) = net {
                engine.set_exit(net.clone(), None)
            }
            engine.set_knobs(*knobs);
            let (mut st, mut d, mut l) = (st.clone(), dug, locks);
            let done = play(&mut engine, &mut st, &mut d, &mut l, 0);
            out.push(if done { l - locks } else { 999 }.to_string());
        }
        println!("{}", out.join(","));
    }
}

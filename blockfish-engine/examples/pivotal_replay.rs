//! Offline matched first-move interventions. Only Observation reaches Engine.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde::Deserialize;
use std::{
    convert::TryInto,
    io::{self, BufRead},
};

#[derive(Deserialize)]
struct Fork {
    seed: String,
    prefix: Vec<Vec<Input>>,
    observed: Observation,
    actions: Vec<Vec<Input>>,
}

fn observe(st: &Stacker, locked: u16, remaining: u16) -> Observation {
    let mut rows = [0; 20];
    for ((y, x), _) in st.matrix() {
        rows[y as usize] |= 1 << x;
    }
    Observation {
        rows,
        locked,
        remaining,
        current: st.current_piece_type().unwrap(),
        hold: st.held(),
        next: st.next().try_into().unwrap(),
        garbage_rows: st.garbage_rows() as u16,
    }
}

fn apply(st: &mut Stacker, mut keys: Vec<Input>) -> u16 {
    assert_eq!(keys.pop(), Some(Input::HD));
    st.run(keys);
    st.hard_drop().1 as u16
}

fn main() {
    let mut engine = Engine::new(Strategy::Kite).unwrap();
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let f: Fork = serde_json::from_str(&line.unwrap()).unwrap();
        let mut original = Stacker::new(
            rules.clone(),
            Config::jstris_100l(Some(f.seed.parse().unwrap())),
        );
        let mut left = 100;
        for keys in f.prefix {
            left -= apply(&mut original, keys);
        }
        let t = f.observed.locked;
        assert_eq!(
            serde_json::to_value(observe(&original, t, left)).unwrap(),
            serde_json::to_value(f.observed).unwrap()
        );
        let mut outputs = vec![];
        for first in f.actions {
            let mut st = original.clone();
            let mut rem = left - apply(&mut st, first);
            let mut gain = vec![left - rem];
            for j in 1..12 {
                if rem > 0 && !st.is_top_out() {
                    let o = observe(&st, t + j, rem);
                    if let Decision::Play { inputs, .. } = engine.decide(&o, None).unwrap() {
                        rem -= apply(&mut st, inputs);
                    } else {
                        break;
                    }
                }
                gain.push(left - rem);
            }
            outputs.push(gain);
        }
        println!("{}", serde_json::to_string(&outputs).unwrap());
    }
}

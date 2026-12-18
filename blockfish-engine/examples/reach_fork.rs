//! Offline matched first-move interventions. Only Observation reaches Engine.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Bound, Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde::Deserialize;
use serde_json::json;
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
            let mut path = vec![];
            for j in 1..=20 {
                if rem == 0 || st.is_top_out() {
                    break;
                }
                let o = observe(&st, t + j, rem);
                let upper = (Bound { target: 161 }).upper(&o).unwrap();
                let keys = if j < 20 {
                    match engine.decide(&o, None).unwrap() {
                        Decision::Play { inputs, .. } => inputs,
                        Decision::NoMove => Vec::new(),
                        Decision::Stop { .. } => unreachable!(),
                    }
                } else {
                    Vec::new()
                };
                path.push(json!({"observation":o,"upper":upper,"keys":keys}));
                if keys.is_empty() {
                    break;
                }
                rem -= apply(&mut st, keys);
            }
            outputs.push(json!({"path":path,"remaining":rem,"topout":st.is_top_out()}));
        }
        println!("{}", serde_json::to_string(&outputs).unwrap());
    }
}

//! Offline host for measuring coalescence under the same conditional suffix.
//! Derived from reach_resample. The player gets public observations only.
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
struct Trial {
    seed: String,
    prefix: Vec<Vec<Input>>,
    observed: Observation,
    actions: [Vec<Input>; 2],
    worlds: Vec<[u64; 2]>,
    #[serde(default)]
    uniform: bool,
}

fn public(st: &Stacker, locked: u16, remaining: u16) -> Observation {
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
    let strategy = Strategy::Wide;
    let mut engine = Engine::new(strategy).unwrap();
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let job: Trial = serde_json::from_str(&line.unwrap()).unwrap();
        let mut cfg = Config::jstris_100l(Some(job.seed.parse().unwrap()));
        cfg.jstris_first_bag = !job.uniform;
        let mut original = Stacker::new(rules.clone(), cfg);
        let mut left = 100;
        let t = job.observed.locked;
        assert_eq!(job.prefix.len(), usize::from(t));
        for keys in job.prefix {
            left -= apply(&mut original, keys);
        }
        let expected = serde_json::to_value(&job.observed).unwrap();
        assert_eq!(
            serde_json::to_value(public(&original, t, left)).unwrap(),
            expected
        );
        let mask = job.observed.bag_mask().unwrap();
        let residual: Vec<_> = "IOTSZJL"
            .chars()
            .enumerate()
            .filter(|(i, _)| mask & (1 << i) != 0)
            .map(|(_, c)| c)
            .collect();
        let mut out = vec![];
        for [pieces, holes] in job.worlds {
            let mut world = original.clone();
            world.resample_unseen(pieces, holes, residual.clone());
            assert_eq!(
                serde_json::to_value(public(&world, t, left)).unwrap(),
                expected
            );
            let mut pair = vec![];
            for first in &job.actions {
                let mut st = world.clone();
                let mut gain = apply(&mut st, first.clone());
                let mut history = vec![];
                for j in 1..=20 {
                    assert!(!st.is_top_out() && gain < left);
                    let obs = public(&st, t + j, left - gain);
                    if j == 20 {
                        history.push(serde_json::json!([obs, gain]));
                        break;
                    }
                    let Decision::Play { inputs, .. } = engine.decide(&obs, None).unwrap() else {
                        panic!("invalid continuation")
                    };
                    history.push(serde_json::json!([obs, gain, inputs]));
                    gain += apply(&mut st, inputs);
                }
                pair.push(history);
            }
            out.push(pair);
        }
        println!("{}", serde_json::to_string(&out).unwrap());
    }
}

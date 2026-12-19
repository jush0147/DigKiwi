//! Re-label the same historical positions after changing the motion kernel.
//! Original state and future stay inside the host. The policy sees a single
//! public observation at each spawn. No feature or outcome influences sampling.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde::Deserialize;
use std::{
    convert::TryInto,
    io::{self, BufRead},
    rc::Rc,
};

#[derive(Deserialize)]
struct Job {
    seed: String,
    prefix: Vec<Vec<Input>>,
    observed: Observation,
    legacy: Vec<Vec<Input>>,
}

fn play(st: &mut Stacker, mut keys: Vec<Input>) -> u16 {
    assert_eq!(keys.pop(), Some(Input::HD));
    st.run(keys);
    st.hard_drop().1 as u16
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

fn main() {
    let rules = Rc::new(Ruleset::jstris_180());
    let mut agent = Engine::new(Strategy::Wide).unwrap();
    for line in io::stdin().lock().lines() {
        let j: Job = serde_json::from_str(&line.unwrap()).unwrap();
        let mut st = Stacker::new(
            rules.clone(),
            Config::jstris_100l(Some(j.seed.parse().unwrap())),
        );
        let mut rem = 100;
        assert_eq!(j.legacy.len(), 14);
        assert_eq!(j.prefix.len(), j.observed.locked as usize);
        for keys in j.prefix {
            rem -= play(&mut st, keys);
        }
        let t = j.observed.locked;
        assert_eq!(
            serde_json::to_value(public(&st, t, rem)).unwrap(),
            serde_json::to_value(&j.observed).unwrap()
        );
        let mut first = None;
        for (i, expected) in j.legacy.into_iter().enumerate() {
            let o = public(&st, t + i as u16, rem);
            let keys = match agent.decide(&o, None).unwrap() {
                Decision::Play { inputs, .. } => inputs,
                _ => panic!("missing continuation at {}", i),
            };
            if keys != expected && first.is_none() {
                first = Some(i);
            }
            rem -= play(&mut st, keys);
            assert!(!st.is_top_out());
        }
        println!(
            "{}",
            serde_json::to_string(&(first, j.observed.remaining - rem)).unwrap()
        );
    }
}

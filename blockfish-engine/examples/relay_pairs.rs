//! Offline ablation only. Replay the control up to a fork, take one
//! challenger move, then resume V2 Wide on that game's original streams.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde::Deserialize;
use serde_json::json;
use std::{
    convert::TryInto,
    io::{self, BufRead},
};

#[derive(Deserialize)]
struct Job {
    seed: String,
    control: Vec<Vec<Input>>,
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
    let mut relay = Engine::new(Strategy::Relay).unwrap();
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    let rules = std::rc::Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let job: Job = serde_json::from_str(&line.unwrap()).unwrap();
        let mut config = Config::jstris_100l(Some(job.seed.parse().unwrap()));
        config.jstris_first_bag = true;
        let mut control = Stacker::new(rules.clone(), config);
        let mut rem = 100;
        let mut out = vec![];
        for (j, original) in job.control.into_iter().take(141).enumerate() {
            let t = j as u16;
            let obs = public(&control, t, rem);
            let decision = relay.decide(&obs, None).unwrap();
            let log = relay.allocation();
            let Decision::Play { inputs, .. } = decision else {
                panic!("no control action")
            };
            let changed = inputs != original;
            if changed || (out.is_empty() && log[0] == 3) {
                let alt = relay
                    .alternative()
                    .expect("unavailable proposed action")
                    .to_vec();
                assert_ne!(alt, original);
                assert_eq!(changed, log[0] == 2);
                if changed {
                    assert_eq!(alt, inputs);
                }
                let mut fork = control.clone();
                let mut left = rem;
                let mut path = vec![];
                for d in 0..21 {
                    if left == 0 || fork.is_top_out() {
                        break;
                    }
                    let before = public(&fork, t + d, left);
                    let keys = if d == 0 {
                        alt.clone()
                    } else {
                        match wide.decide(&before, None).unwrap() {
                            Decision::Play { inputs, .. } => inputs,
                            Decision::NoMove => break,
                            Decision::Stop { .. } => unreachable!(),
                        }
                    };
                    left -= apply(&mut fork, keys.clone());
                    path.push(json!([before, keys, left]));
                }
                out.push(json!({"locked":t,"log":log,"path":path,"topout":fork.is_top_out()}));
                if changed {
                    break;
                }
            }
            rem -= apply(&mut control, original);
        }
        println!("{}", json!(out));
    }
}

//! Offline paired continuations. Synthetic trials replace both hidden streams.
//! A separately flagged historical replay checks the factual suffix. The
//! continuation policy sees only public spawns.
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
    worlds: Vec<Option<[u64; 2]>>,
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
    let strategy = match std::env::args().nth(1).as_deref() {
        None | Some("kite") => Strategy::Kite,
        Some("flux") => Strategy::Flux,
        Some("wide") => Strategy::Wide,
        Some("pivot") => Strategy::Pivot,
        Some("reach") => Strategy::Reach,
        _ => panic!("expected flux, kite, wide, pivot or reach"),
    };
    // Optional retrospective follow-up. Retain the original 20-lock output by default.
    let long = match std::env::args().nth(2).as_deref() {
        None => false,
        Some("--through-161") => true,
        _ => panic!("expected --through-161"),
    };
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
        for replacement in job.worlds {
            let mut world = original.clone();
            if let Some([pieces, holes]) = replacement {
                world.resample_unseen(pieces, holes, residual.clone());
            } else {
                // Explicit witness replay, kept separate from synthetic samples.
                assert!(job.uniform && long);
            }
            assert_eq!(
                serde_json::to_value(public(&world, t, left)).unwrap(),
                expected
            );
            let mut pair = vec![];
            for first in &job.actions {
                let mut st = world.clone();
                let mut gain = apply(&mut st, first.clone());
                let mut path = vec![gain];
                let horizon = if long {
                    161u16.checked_sub(t).unwrap()
                } else {
                    20
                };
                assert!(horizon > 0);
                let mut history = vec![];
                for j in 1..horizon {
                    if gain == left || st.is_top_out() {
                        break;
                    }
                    let obs = public(&st, t + j, left - gain);
                    if long {
                        let upper = blockfish::decision::Bound { target: 161 }
                            .upper(&obs)
                            .unwrap();
                        history.push((obs.clone(), upper));
                    }
                    match engine.decide(&obs, None).unwrap() {
                        Decision::Play { inputs, .. } => gain += apply(&mut st, inputs),
                        Decision::NoMove => break,
                        Decision::Stop { .. } => unreachable!(),
                    }
                    path.push(gain);
                }
                pair.push(if long {
                    serde_json::json!([path, st.is_top_out(), history])
                } else {
                    serde_json::json!([path, st.is_top_out()])
                });
            }
            out.push(pair);
        }
        println!("{}", serde_json::to_string(&out).unwrap());
    }
}

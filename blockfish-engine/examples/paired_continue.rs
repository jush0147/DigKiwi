//! Development only. Reconstruct one prefix, then compare fixed continuations.
//! Only the host owns Stacker, the seed and the sibling runs.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Bound, Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::{convert::TryInto, time::Instant};

#[derive(Clone)]
struct Host {
    game: Stacker,
    locked: u16,
    remaining: u16,
}

impl Host {
    fn observe(&self) -> Observation {
        let mut rows = [0; 20];
        for ((y, x), _) in self.game.matrix() {
            rows[y as usize] |= 1 << x;
        }
        Observation {
            current: self.game.current_piece_type().unwrap(),
            next: self.game.next().try_into().unwrap(),
            hold: self.game.held(),
            garbage_rows: self.game.garbage_rows() as u16,
            remaining: self.remaining,
            locked: self.locked,
            rows,
        }
    }

    fn run(&mut self, policy: Strategy, limit: u16) -> Value {
        let mut engine = Engine::new(policy).unwrap();
        let mut moves = Vec::new();
        let status = loop {
            if self.game.is_top_out() {
                break "topout";
            }
            if self.remaining == 0 {
                break "finish";
            }
            if self.locked == limit {
                break "limit";
            }
            let obs = self.observe();
            let start = Instant::now();
            let decision = engine.decide(&obs, None).unwrap();
            let us = start.elapsed().as_micros() as u64;
            let mut keys = match decision {
                Decision::Play { inputs, .. } => inputs,
                Decision::NoMove => break "no_move",
                Decision::Stop { .. } => unreachable!(),
            };
            moves.push(json!({
                "observation": obs, "keys": keys, "wall_us": us,
                "upper_161": (Bound { target: 161 }).upper(&obs).unwrap()
            }));
            assert_eq!(keys.pop(), Some(Input::HD));
            self.game.run(keys);
            let dug = self.game.hard_drop().1 as u16;
            assert!(dug <= 1);
            self.remaining -= dug;
            self.locked += 1;
        };
        json!({"arm":policy, "status":status, "pieces":self.locked, "cleared":100-self.remaining,
               "moves":moves})
    }
}

// Reconstruct audit-only fields from archived inputs. This mode never calls Engine.
fn audit(mut host: Host) {
    let paths: Vec<Vec<Input>> = serde_json::from_reader(std::io::stdin()).unwrap();
    let mut turns = Vec::new();
    for mut keys in paths {
        let obs = host.observe();
        let deadline = host.game.deadline().to_vec();
        let spawned = host.game.garbage_spawned();
        assert_eq!(keys.pop(), Some(Input::HD));
        host.game.run(keys.clone());
        keys.push(Input::HD);
        let (piece, y, x, rotation) = host.game.current_piece_ghost().unwrap();
        let cells = || host.game.ruleset().coords(piece, rotation);
        let row = y + cells().map(|p| p.0).min().unwrap() as i16;
        let column = x + cells().map(|p| p.1).min().unwrap() as i16;
        turns.push(json!({
            "observation": obs, "mask": obs.bag_mask().unwrap(), "deadline": deadline,
            "spawned": spawned, "upper_161": (Bound { target: 161 }).upper(&obs).unwrap(),
            "wall_us":0, "decision":Decision::Play {piece, row, column, rotation:rotation.rem_euclid(4) as u8, inputs:keys}
        }));
        host.remaining -= host.game.hard_drop().1 as u16;
        host.locked += 1;
    }
    println!(
        "{}",
        json!({"turns":turns, "cleared":100-host.remaining, "topout": host.game.is_top_out()})
    );
}

fn main() {
    let mut args = std::env::args().skip(1);
    let seed = args.next().unwrap();
    let mode = args.next().unwrap();
    assert!(args.next().is_none());
    let mut host = Host {
        game: Stacker::new(
            Ruleset::jstris_180().into(),
            Config::jstris_100l(Some(seed.parse().unwrap())),
        ),
        locked: 0,
        remaining: 100,
    };
    if mode == "--audit" {
        return audit(host);
    }
    let source: Strategy = mode.parse().unwrap();
    let prefix = host.run(source, 100);
    assert_eq!(prefix["status"], "limit");
    assert!(host.remaining <= 41);
    let mut arms = vec![
        Strategy::Kite,
        Strategy::Wide,
        Strategy::Pivot,
        Strategy::Surge,
    ];
    if !arms.contains(&source) {
        arms.push(source);
    }
    // Play the control to termination for a complete path hash check.
    let results: Vec<_> = arms
        .into_iter()
        .map(|arm| {
            host.clone()
                .run(arm, if arm == source { 1000 } else { 175 })
        })
        .collect();
    println!(
        "{}",
        json!({"seed":seed, "prefix":prefix,"suffixes":results})
    );
}

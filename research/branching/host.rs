// Offline simulator only. Like digkiwi-play, only observations enter Wide.
// Fork once on an external request. The decision client never gets a tape.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Bound, Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::{
    io::{self, BufRead, Write},
    time::Instant,
};

fn obs(s: &Stacker, locked: u16, remaining: u16) -> Observation {
    let mut rows = [0; 20];
    for ((i, j), _) in s.matrix() {
        rows[i as usize] |= 1 << j;
    }
    Observation {
        rows,
        locked,
        remaining,
        current: s.current_piece_type().unwrap(),
        hold: s.held(),
        next: s.next().try_into().unwrap(),
        garbage_rows: s.garbage_rows() as u16,
    }
}

fn play(st: &mut Stacker, d: &Decision) -> u16 {
    let Decision::Play { piece, inputs, .. } = d else {
        panic!("missing move")
    };
    assert_eq!(inputs.last(), Some(&Input::HD));
    st.run(inputs[..inputs.len() - 1].to_vec());
    assert_eq!(st.current_piece_type(), Some(*piece));
    st.hard_drop().1 as u16
}
fn row(s: &Stacker, o: &Observation, d: &Decision, us: u64) -> Value {
    json!({"observation":o,"decision":d,"wall_us":us,"deadline":s.deadline(),
      "spawned":s.garbage_spawned(),"mask":o.bag_mask().unwrap(),
      "upper_161":(Bound{target:161}).upper(o).unwrap()})
}

fn main() {
    let mut input = io::stdin().lock().lines();
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    while let Some(seed) = input.next() {
        let seed = seed.unwrap();
        let cfg = Config::jstris_100l(Some(seed.parse().unwrap()));
        let mut st = Stacker::new(Ruleset::jstris_180().into(), cfg);
        let mut remaining = 100;
        let mut turns = vec![];
        let mut fork = None;
        for arm in ["branch", "wide"] {
            if arm == "wide" {
                if let Some((s, left, prefix)) = fork.take() {
                    st = s;
                    remaining = left;
                    turns = prefix;
                }
            }
            let status = loop {
                if st.is_top_out() {
                    break "topout";
                }
                if remaining == 0 {
                    break "finish";
                }
                if turns.len() == 240 {
                    break "limit";
                }
                let o = obs(&st, turns.len() as u16, remaining);
                let timer = Instant::now();
                let mut d = wide.decide(&o, None).unwrap();
                let us = timer.elapsed().as_micros() as u64;
                if !matches!(d, Decision::Play { .. }) {
                    turns.push(row(&st, &o, &d, us));
                    break "no_move";
                }
                if arm == "branch" && (6..117).contains(&turns.len()) {
                    println!("{}", json!([o, d]));
                    io::stdout().flush().unwrap();
                    let override_move: Option<Decision> =
                        serde_json::from_str(&input.next().unwrap().unwrap()).unwrap();
                    if let Some(next) = override_move {
                        if fork.is_none() {
                            fork = Some((st.clone(), remaining, turns.clone()));
                        }
                        d = next;
                    }
                }
                turns.push(row(&st, &o, &d, us));
                remaining -= play(&mut st, &d);
            };
            let locks = turns.len() - usize::from(status == "no_move");
            let end = json!({"seed":seed,"strategy":arm,"status":status,"source":"reject","limit":240,
                "pieces":locks,"bound":null,"cleared":100-remaining});
            println!("{}", json!({"turns":turns,"end":end}));
            io::stdout().flush().unwrap();
        }
    }
}

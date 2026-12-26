// Offline environment. No decision takes a tape, seed or a world index.
// Run both fixed plans and assign them by the public lookup during analysis.
use block_stacker::{Config, Ruleset, Stacker};
use blockfish::{
    decision::{Decision, Engine, Observation, Strategy},
    Input, StackerExt,
};
use serde_json::{json, Value};
use std::io::{self, BufRead};

fn public(st: &Stacker, t: u16, left: u16) -> Observation {
    let mut rows = [0; 20];
    for ((y, x), _) in st.matrix() {
        rows[y as usize] |= 1 << x;
    }
    Observation {
        rows,
        locked: t,
        remaining: left,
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
fn play(
    wide: &mut Engine,
    mut st: Stacker,
    o: &Observation,
    plan: &[Vec<Input>],
    end: u16,
) -> Value {
    let mut left = o.remaining;
    let mut trace = vec![];
    let mut t = o.locked;
    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if left == 0 {
            break "finish";
        }
        if t == end {
            break "limit";
        }
        let obs = public(&st, t, left);
        let keys = if let Some(v) = plan.get((t - o.locked) as usize) {
            v.clone()
        } else {
            let Decision::Play { inputs, .. } = wide.decide(&obs, None).unwrap() else {
                break "no_move";
            };
            inputs
        };
        trace.push(json!([obs, keys]));
        left -= apply(&mut st, keys);
        t += 1;
    };
    json!({"trace":trace,"pieces":t,"remaining":left,"status":status})
}
fn main() {
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    for row in io::stdin().lock().lines() {
        let job: Value = serde_json::from_str(&row.unwrap()).unwrap();
        let seed = job["seed"].as_str().unwrap().parse().unwrap();
        let mut st = Stacker::new(
            Ruleset::jstris_180().into(),
            Config::jstris_100l(Some(seed)),
        );
        let mut left = 100;
        let prefix: Vec<Vec<Input>> = serde_json::from_value(job["prefix"].clone()).unwrap();
        let t = prefix.len() as u16;
        for keys in prefix {
            left -= apply(&mut st, keys);
        }
        let root = public(&st, t, left);
        assert_eq!(json!(root), job["o"]);
        let plans: [Vec<Vec<Input>>; 2] = serde_json::from_value(job["plans"].clone()).unwrap();
        assert_eq!(plans[0][..2], plans[1][..2]);
        let mut output = vec![];
        let mut visit = |world: &Stacker, end: u16, index: usize| {
            let arms: Vec<_> = plans
                .iter()
                .map(|p| play(&mut wide, world.clone(), &root, p, end))
                .collect();
            output.push(json!([index, arms]));
        };
        visit(&st, 240, 0);
        // Stratify the separate probes by the two new public letters at
        // move three. Retain the first draw in each of the 12 strata.
        let residual: Vec<char> = "IOTSZJL"
            .chars()
            .enumerate()
            .filter(|(j, _)| root.bag_mask().unwrap() & (1 << j) != 0)
            .map(|(_, p)| p)
            .collect();
        assert_eq!(residual.len(), 4);
        let mut seen = vec![];
        for (index, seeds) in job["draws"].as_array().unwrap().iter().enumerate() {
            let mut world = st.clone();
            world.resample_unseen(
                seeds[0].as_u64().unwrap(),
                seeds[1].as_u64().unwrap(),
                residual.clone(),
            );
            assert_eq!(json!(public(&world, t, left)), job["o"]);
            let mut probe = world.clone();
            for keys in &plans[0][..2] {
                apply(&mut probe, keys.clone());
            }
            let h = probe.next()[3..].to_vec();
            if seen.contains(&h) {
                continue;
            }
            seen.push(h);
            visit(&world, t + 24, index + 1);
            if seen.len() == 12 {
                break;
            }
        }
        assert_eq!(seen.len(), 12);
        println!("{}", json!(output));
    }
}

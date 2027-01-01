// Lookup depends only on observation history. The index of R is counted
// down from the currently visible top garbage line as digs accumulate.
fn run(mut st: Stacker, initial: &Observation, program: &Value) -> Value {
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    let mut remaining = initial.remaining;
    let mut trace = vec![];
    let mut t = initial.locked;
    let g = initial.garbage_rows;
    let mut active = true;
    let mut w = String::new();
    let mut n = 0;
    let status = loop {
        if st.is_top_out() {
            break "topout";
        }
        if remaining == 0 {
            break "finish";
        }
        if t == 240 {
            break "limit";
        }
        let obs = public(&st, t, remaining);
        let j = t - initial.locked;
        let d = initial.remaining - remaining;
        if d > g || j >= g + 3 {
            active = false
        }
        let mut key = String::new();
        if active {
            if j > 0 && j <= g - 3 {
                w.push(obs.next[4]);
            }
            let mut hole = String::from("?");
            if obs.garbage_rows + d > g {
                let index = (obs.garbage_rows + d - g - 1) as usize;
                let mask = obs.rows[index] ^ 1023;
                assert!(mask.is_power_of_two());
                hole = mask.trailing_zeros().to_string();
            }
            key = format!("{j}/{w}/{hole}");
        }
        let keys = if active && program.get(&key).is_some() {
            n += 1;
            serde_json::from_value(program[&key].clone()).unwrap()
        } else {
            active = false;
            let Decision::Play { inputs, .. } = wide.decide(&obs, None).unwrap() else {
                break "no_move";
            };
            inputs
        };
        trace.push(json!([obs, keys]));
        remaining -= apply(&mut st, keys);
        t += 1;
    };
    json!({"trace":trace,"pieces":t,"remaining":remaining,"status":status,"script":n})
}

fn main() {
    for line in io::stdin().lock().lines() {
        let job: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let seed = job["seed"].as_str().unwrap().parse().unwrap();
        let mut st = Stacker::new(
            Ruleset::jstris_180().into(),
            Config::jstris_100l(Some(seed)),
        );
        let prefix: Vec<Vec<Input>> = serde_json::from_value(job["prefix"].clone()).unwrap();
        let t = prefix.len() as u16;
        let mut left = 100;
        for steps in prefix {
            left -= apply(&mut st, steps)
        }
        let root = public(&st, t, left);
        assert_eq!(json!(root), job["o"]);
        let pair: Vec<_> = job["programs"]
            .as_array()
            .unwrap()
            .iter()
            .map(|p| run(st.clone(), &root, p))
            .collect();
        println!("{}", json!(pair))
    }
}

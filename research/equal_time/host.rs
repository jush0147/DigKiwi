// Append to the unmodified observation, apply and Wide loop of Option Value.
fn remaining_types(o: &Observation) -> Vec<char> {
    let mask = o.bag_mask().unwrap();
    "IOTSZJL"
        .chars()
        .enumerate()
        .filter(|(j, _)| mask & (1 << j) != 0)
        .map(|(_, p)| p)
        .collect()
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
        let base = public(&st, t, left);
        let old = &job["old"];
        st.resample_unseen(
            old[0].as_u64().unwrap(),
            old[1].as_u64().unwrap(),
            remaining_types(&base),
        );
        let initial: Vec<Vec<Input>> = serde_json::from_value(job["initial"].clone()).unwrap();
        let u = t + initial.len() as u16;
        for keys in initial {
            left -= apply(&mut st, keys);
        }
        assert_eq!(base.remaining - left, 7);
        let o = public(&st, u, left);
        assert_eq!(json!(o), job["o"]);
        let plans: Vec<Vec<Vec<Input>>> = serde_json::from_value(job["plans"].clone()).unwrap();
        let mut output = vec![];
        for draw in job["draws"].as_array().unwrap() {
            let mut world = st.clone();
            if !draw.is_null() {
                world.resample_unseen(
                    draw[0].as_u64().unwrap(),
                    draw[1].as_u64().unwrap(),
                    remaining_types(&o),
                );
            }
            assert_eq!(json!(public(&world, u, left)), job["o"]);
            let mut arms = vec![];
            for plan in &plans {
                arms.push(play(&mut wide, world.clone(), &o, plan, t + 24));
            }
            output.push(arms);
        }
        println!("{}", json!(output));
    }
}

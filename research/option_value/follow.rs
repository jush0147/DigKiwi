// Appended to the same public(), apply() and play() as the original host.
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
        let residual: Vec<char> = "IOTSZJL"
            .chars()
            .enumerate()
            .filter(|(j, _)| root.bag_mask().unwrap() & (1 << j) != 0)
            .map(|(_, p)| p)
            .collect();
        let mut output = vec![];
        for item in job["conditions"].as_array().unwrap() {
            let mut world = st.clone();
            world.resample_unseen(
                item[1].as_u64().unwrap(),
                item[2].as_u64().unwrap(),
                residual.clone(),
            );
            let mut pair = vec![];
            for (arm, plan) in plans.iter().enumerate() {
                let mut probe = world.clone();
                let mut remain = left;
                for keys in plan {
                    remain -= apply(&mut probe, keys.clone());
                }
                let after_three = public(&probe, t + 3, remain);
                let mut word = after_three.next[2..].to_vec();
                assert_eq!(word.len(), 3);
                for c in &residual {
                    if !word.contains(c) {
                        word.push(*c);
                    }
                }
                assert_eq!(word.len(), 4);
                let name = word.into_iter().collect::<String>();
                let path = &job["routes"][arm][&name];
                if path.is_null() {
                    pair.push(Value::Null);
                } else {
                    let route: Vec<Vec<Input>> = serde_json::from_value(path.clone()).unwrap();
                    assert_eq!(&route[..3], plan.as_slice());
                    pair.push(play(&mut wide, world.clone(), &root, &route, t + 24));
                }
            }
            output.push(json!([item[0], pair]));
        }
        println!("{}", json!(output));
    }
}

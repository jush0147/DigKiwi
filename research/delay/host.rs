// Local evaluator. Prefix and suffix are played in the pinned 100L simulator.
// A query returns only the next public observation and Wide recommendation.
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
        let o = public(&st, t, left);
        if job["query"] == true {
            assert!(!st.is_top_out() && left > 0);
            let d = wide.decide(&o, None).unwrap();
            println!("{}", json!([o,d]));
        } else {
            let plan: Vec<Vec<Input>> = serde_json::from_value(job["plan"].clone()).unwrap();
            assert_eq!(json!(o), job["o"]);
            println!("{}", play(&mut wide, st, &o, &plan, 240));
        }
    }
}

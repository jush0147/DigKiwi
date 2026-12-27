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
        assert_eq!(json!(o), job["o"]);
        let plans: Vec<Vec<Vec<Input>>> = serde_json::from_value(job["plans"].clone()).unwrap();
        let arms: Vec<_> = plans
            .iter()
            .map(|p| play(&mut wide, st.clone(), &o, p, t + 14))
            .collect();
        println!("{}", json!(arms));
    }
}

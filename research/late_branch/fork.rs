// Only the environment sees the seed. The forced sequence was issued
// before reading any sources beyond the public observation.
fn main() {
    let mut wide = Engine::new(Strategy::Wide).unwrap();
    for row in io::stdin().lock().lines() {
        let job: Value = serde_json::from_str(&row.unwrap()).unwrap();
        let seed = job["seed"].as_str().unwrap().parse().unwrap();
        let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
        let prefix: Vec<Vec<Input>> = serde_json::from_value(job["prefix"].clone()).unwrap();
        let t = prefix.len() as u16;
        let mut left = 100;
        for keys in prefix {
            left -= apply(&mut st, keys);
        }
        let root = public(&st,t,left);
        assert_eq!(json!(root), job["o"]);
        let plan: Vec<Vec<Input>> = serde_json::from_value(job["keys"].clone()).unwrap();
        let result = play(&mut wide, st, &root, &plan, 240);
        println!("{}", result);
    }
}

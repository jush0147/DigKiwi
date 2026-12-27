// Only this offline host receives the seed. Subsequent plan lookup uses
// a lock index and up to three newly revealed letters, one per lock.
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
        let mut t = prefix.len() as u16;
        for keys in prefix {
            left -= apply(&mut st, keys);
        }
        assert_eq!(json!(public(&st,t,left)), job["o"]);
        let mut word = String::new();
        let mut trace = vec![];
        let mut used = 0;
        for j in 0..9 {
            if st.is_top_out() {break;}
            let obs = public(&st,t,left);
            if (1..=3).contains(&j) {
                word.push(obs.next[4]);
            }
            let key = format!("{}{}", j, word);
            let v = &job["policy"][key];
            if v.is_null(){break;}
            let keys: Vec<Input> = serde_json::from_value(v.clone()).unwrap();
            trace.push(json!([obs, keys]));
            left -= apply(&mut st, keys);
            t += 1;
            used += 1;
        }
        assert!(used>0 && left>0);
        let mut out = if st.is_top_out() {
            json!({"trace":[], "pieces":t,"remaining":left,"status":"topout"})
        } else {
            let handoff = public(&st,t,left);
            play(&mut wide,st,&handoff,&[],240)
        };
        trace.append(out["trace"].as_array_mut().unwrap());
        out["trace"] = json!(trace);
        out["used"] = json!(used);
        println!("{}",out);
    }
}

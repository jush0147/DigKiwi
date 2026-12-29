// Replay the entire patched tape. Use the actual public preview at lock two.
fn main() {
    for row in io::stdin().lock().lines() {
        let job: Value = serde_json::from_str(&row.unwrap()).unwrap();
        let seed = job["seed"].as_str().unwrap().parse().unwrap();
        let mut st = Stacker::new(Ruleset::jstris_180().into(), Config::jstris_100l(Some(seed)));
        let mut left = 100;
        let mut trace = vec![];
        let mut t = 0;
        for slot in job["slots"].as_array().unwrap() {
            let obs = public(&st,t,left);
            assert_eq!(json!(obs),slot["o"]);
            let mut play = |o: Observation, v: &Value| {
                let k: Vec<Input> = serde_json::from_value(v.clone()).unwrap();
                trace.push(json!([o,k]));
                left -= apply(&mut st,k);
                t+=1;
            };
            play(obs,&slot["keys"]);
            if let Some(table)=slot["lookup"].as_object() {
                let next=public(&st,t,left);
                let letter=next.next[4].to_string();
                let k: Vec<Input>=serde_json::from_value(table[&letter].clone()).unwrap();
                trace.push(json!([next,k]));
                left -= apply(&mut st,k);
                t+=1;
            }
        }
        println!("{}",json!({"trace":trace,"pieces":t,"remaining":left,"topout":st.is_top_out()}));
    }
}

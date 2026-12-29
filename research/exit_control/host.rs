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
        let good: Vec<Vec<Input>> = serde_json::from_value(job["pos"].clone()).unwrap();
        let other: Vec<Vec<Input>> = serde_json::from_value(job["neg"].clone()).unwrap();
        let n = good.len();
        assert!((3..=5).contains(&n));
        assert_eq!(other.len(), n);
        assert_eq!(other[0], good[0]);
        // Activate a three-lock suffix only after executing the public prefix.
        let mut probe = st.clone();
        let mut remaining = left;
        for keys in &good {
            remaining -= apply(&mut probe, keys.clone());
        }
        assert_eq!(usize::from(left - remaining), n-1);
        let seen = public(&probe, t+n as u16, remaining);
        let word: String = seen.next.iter().skip(5-n).take(n-3).collect();
        let mut plans = vec![good[..1].to_vec(), other, good.clone()];
        if let Some(k) = job["book"].get(&word) {
            let suffix: Vec<Vec<Input>> = serde_json::from_value(k.clone()).unwrap();
            assert_eq!(suffix.len(), 3);
            let mut full = good;
            full.extend(suffix);
            plans.push(full);
        }
        let arms: Vec<_> = plans
            .iter()
            .map(|p| play(&mut wide, st.clone(), &o, p, 240))
            .collect();
        println!("{}", json!({"word":word,"arms":arms}));
    }
}

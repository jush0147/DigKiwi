include!("native.rs");
const TYPES: &str = "IJLOSTZ";
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    let mut tab = HashMap::new();
    for g in 3..=9 {
        let mut second = HashMap::new();
        let mut rows = 0;
        for a in TYPES.chars() {
            for x in 0..10 {
                for (b, m1) in native(&r, [0; 9], x, g, a, true) {
                    for y in 0..10 {
                        if y == x {
                            continue;
                        }
                        for p in TYPES.chars() {
                            let k = (a, p, x, y);
                            let m2 = second.entry((b, y, p)).or_insert_with(|| {
                                native(&r, b, y, (g - 1).max(3), p, true)
                                    .into_values()
                                    .next()
                            });
                            if let Some(end) = m2 {
                                rows += 1;
                                if g == 3 {
                                    tab.entry(k).or_insert_with(|| format!("{m1}{end}"));
                                }
                            }
                        }
                    }
                }
            }
        }
        eprintln!(
            "g={g} tested {} distinct second queries, {rows} passing edges",
            second.len()
        );
        // Check exact support, including all failed pairs and all heights.
        let mut ok = BTreeSet::new();
        for a in TYPES.chars() {
            for x in 0..10 {
                for b in native(&r, [0; 9], x, g, a, true).keys() {
                    for (&(c, y, p), v) in &second {
                        if v.is_some() && c == *b {
                            ok.insert((a, p, x, y));
                        }
                    }
                }
            }
        }
        assert!(ok == tab.keys().copied().collect());
    }
    for (&(a, b, x, y), path) in tab.iter().collect::<BTreeMap<_, _>>() {
        println!("{a}{b} {x}{y} {path}");
    }
}

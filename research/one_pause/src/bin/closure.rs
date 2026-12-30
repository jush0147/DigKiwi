// Cross-check the unique preparation with an independent move traversal
// over Cap and shape offsets. No Stacker states or original answer table.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
fn main() {
    let lib = library();
    let data: Vec<[serde_json::Value; 2]> = serde_json::from_reader(std::io::stdin()).unwrap();
    for [l, r] in data {
        let k = r["k"].as_u64().unwrap() as usize;
        let steps = r["steps"].as_array().unwrap();
        let before = cap(&serde_json::from_value::<Vec<u16>>(
            steps[steps.len() - 2]["cap"].clone(),
        )
        .unwrap());
        let follow = r["o"]["next"][0].as_str().unwrap().chars().next().unwrap();
        let mut counts = vec![];
        let mut options = vec![];
        for p in ['J', follow, 'Z'] {
            let locks = lib[&p].scalar(&before, 9, 8, false).1;
            assert!(!locks.keys().any(|x| x.0));
            if p == 'Z' {
                continue;
            }
            let mut tall = 0;
            let mut total = 0;
            for ((dig, b), keys) in locks {
                total += 1;
                assert!(!dig && mass(&b) == mass(&before) + 4);
                if highest(&b) > 10 {
                    tall += 1;
                    continue;
                }
                for t in ['Z', if p == 'J' { follow } else { 'J' }] {
                    for ((d, v), w) in lib[&t].scalar(&b, 9, 8, false).1 {
                        if d {
                            options.push((
                                p,
                                keys.clone(),
                                small(&b).to_vec(),
                                t,
                                w,
                                small(&v).to_vec(),
                            ))
                        }
                    }
                }
            }
            counts.push((p, total, tall));
        }
        for (j, obj) in [&l, &r].iter().enumerate() {
            let b = cap(&serde_json::from_value::<Vec<u16>>(
                obj["steps"][steps.len() - 1]["cap"].clone(),
            )
            .unwrap());
            let mut mask = 0u16;
            for bits in 0..16 {
                let mut row = before;
                let mut i = 0;
                for y in 0..15 {
                    for x in 0..10 {
                        if ((b[y] ^ before[y]) >> x) & 1 == 1 {
                            if bits >> i & 1 == 1 {
                                row[y] |= 1 << x
                            }
                            i += 1;
                        }
                    }
                }
                assert_eq!(i, 4);
                for p in ['Z', follow] {
                    if lib[&p].scalar(&row, 9, 8, false).1.keys().any(|v| v.0) {
                        assert_eq!(p, 'Z');
                        mask |= 1 << bits;
                    }
                }
            }
            assert_eq!(mask, if j == 0 { 0 } else { 0xf0f0 });
        }
        assert_eq!(options.len(), 1);
        println!("{}", serde_json::json!([k, counts, options]));
    }
}

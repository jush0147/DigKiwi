//! Next dig masks and a scalar audit for the final dig.
#![allow(dead_code, unused_imports)]
include!(concat!(env!("OUT_DIR"), "/audit.rs"));
fn main() {
    let lib = library();
    let mut count = 0;
    let mut tested = 0;
    let audit = std::env::args().any(|s| s == "audit");
    for l in io::stdin().lock().lines() {
        let (v, g, p): (Vec<u16>, usize, char) = serde_json::from_str(&l.unwrap()).unwrap();
        let b = cap(&v);
        let s = &lib[&p];
        assert!(highest(&b) <= 10 && highest(&b) + g <= 19);
        let mut possible = 0;
        for (r, cells) in s.cells.iter().enumerate() {
            let &(y, x) = cells.iter().min().unwrap();
            for k in 0..10 {
                possible |= s.guard(&b, Pos(-y, k - x, r as i32)) & (1 << k);
            }
        }
        let m = if possible == 0 {
            0
        } else {
            tested += 1;
            dig(&s.reach(&b, g, false).locks)
        };
        assert_eq!(m & !possible, 0);
        if audit {
            for x in 0..10 {
                if possible >> x & 1 != 0 {
                    let path = s.scalar(&b, g, x, false).1;
                    let ok = path.iter().any(|((d, _), k)| *d && k.len() <= 39);
                    assert_eq!(m >> x & 1 == 1, ok);
                }
            }
        }
        count += 1;
        println!("{m}");
    }
    eprintln!("queries {count} closures {tested}");
}

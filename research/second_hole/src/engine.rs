#![allow(dead_code, unused_imports)]
include!("../../visible_bridges/native.rs");

// Generate all outcomes at the actual garbage height, including non-dig line clears.
pub fn all(b: &Cap, h: u8, g: usize, p: char, dig: bool) -> BTreeSet<u128> {
    let rules = Rc::new(Ruleset::jstris_180());
    let start = make(&rules, *b, &pad(h, g), None, p, &['O'; 5]);
    let mut queue = std::collections::VecDeque::from([start]);
    let mut seen = BTreeSet::new();
    let mut locks = BTreeSet::new();
    let mut out = BTreeSet::new();
    while let Some(s) = queue.pop_front() {
        let (_, y, x, d, ghost) = s.current_piece().unwrap();
        assert!(y < 50);
        if !seen.insert((y, x, d.rem_euclid(4))) {
            continue;
        }
        if locks.insert((ghost, x, d.rem_euclid(4)))
            && rules
                .coords(p, d)
                .all(|(i, _)| ghost + (i as i16) < (g + 9) as i16)
        {
            let mut z = s.clone();
            let (_, dug) = z.hard_drop();
            if dug == usize::from(dig) {
                assert!(!z.is_top_out());
                out.insert(super::pack(&cap(&z)));
            }
        }
        for k in "lr><2v".chars() {
            let mut z = s.clone();
            if step(&mut z, k) {
                queue.push_back(z)
            }
        }
    }
    out
}

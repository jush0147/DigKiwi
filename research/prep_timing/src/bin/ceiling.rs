#![allow(dead_code, unused_imports)]
include!("../../../visible_bridges/native.rs");
type Ends = BTreeMap<Vec<(i16, i16)>, String>;
fn test(r: &Rc<Ruleset>, b: &[u16], g: u16, h: u16, p: char) -> (usize, Ends) {
    let mut cells = vec![];
    for i in 0..g {
        for x in 0..10 {
            if x != (h + g - 1 - i) % 10 {
                cells.push(((i, x), 'G'))
            }
        }
    }
    for (i, line) in b.iter().enumerate() {
        for x in 0..10 {
            if line >> x & 1 != 0 {
                cells.push(((g + i as u16, x), 'H'))
            }
        }
    }
    let st = Stacker::from_jstris_state(r.clone(), &cells, &[], p, None, &['O'; 5]);
    assert!(!st.is_top_out());
    let mut seen = BTreeSet::new();
    let mut success = Ends::new();
    let mut work = vec![(st, String::new())];
    let mut i = 0;
    while i < work.len() {
        let (s, path) = work[i].clone();
        i += 1;
        let (_, y, x, d, _) = s.current_piece().unwrap();
        assert!(y < 40);
        if !seen.insert((y, x, d.rem_euclid(4))) {
            continue;
        }
        let (_, ghost, _, _) = s.current_piece_ghost().unwrap();
        let mut pose = r
            .coords(p, d)
            .map(|(i, j)| (i as i16 + ghost + 1 - g as i16, j as i16 + x))
            .collect::<Vec<_>>();
        pose.sort();
        if pose.last().unwrap().0 <= 11 {
            let mut test = s.clone();
            let (lines, dug) = test.hard_drop();
            assert!(!test.is_top_out());
            success
                .entry(pose)
                .or_insert_with(|| format!("{path}! ({lines},{dug})"));
        }
        for c in "lr><2v".chars() {
            let mut v = s.clone();
            if step(&mut v, c) {
                work.push((v, format!("{path}{c}")))
            }
        }
    }
    (seen.len(), success)
}

fn main() {
    let r = Rc::new(Ruleset::jstris_180());

    let b = [64; 11];
    for g in 3..=9 {
        let (states, ends) = test(&r, &b, g, 9, 'T');
        let dig: Vec<_> = ends.iter().filter(|(p, _)| p[0].0 == 0).collect();
        assert_eq!(dig.len(), usize::from(g < 9));
        println!(
            "garbage={g} states={states} low_endpoints={} dig={dig:?}",
            ends.len()
        );
    }
}

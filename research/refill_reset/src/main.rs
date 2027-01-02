// Full movement enumeration via engine commands. Cap length is not truncated to nine.
#![allow(dead_code, unused_imports)]
include!("../../visible_bridges/native.rs");
use std::io::{self, BufRead};
type Task = (Vec<u16>, usize, u8, char, bool);
fn scan(r: &Rc<Ruleset>, (b, g, h, p, spare): Task) -> Vec<(bool, Vec<u16>, String)> {
    assert!(g + b.len() <= 19 && g <= 9 && h < 10);
    let mut cells = vec![];
    for (i, x) in pad(h, g).into_iter().enumerate() {
        for j in 0..10 {
            if j != x {
                cells.push((((g - 1 - i) as u16, j as u16), 'G'))
            }
        }
    }
    for (i, v) in b.iter().enumerate() {
        for j in 0..10 {
            if v >> j & 1 != 0 {
                cells.push((((g + i) as u16, j), 'H'))
            }
        }
    }
    let init = Stacker::from_jstris_state(r.clone(), &cells, &[], p, None, &['Z'; 5]);
    let mut q = std::collections::VecDeque::from([(init, String::new())]);
    let mut seen = BTreeSet::new();
    let mut locked = BTreeSet::new();
    let mut out = BTreeMap::new();
    while let Some((s, path)) = q.pop_front() {
        let (_, y, x, rot, ghost) = s.current_piece().unwrap();
        let a = rot.rem_euclid(4);
        if !seen.insert((y, x, a)) {
            continue;
        }
        if locked.insert((ghost, x, a)) {
            let mut t = s.clone();
            let (_, d) = t.hard_drop();
            assert!(d <= 1);
            if spare || d == 1 {
                assert!(!t.is_top_out());
                let mut v = vec![0u16; 15];
                for ((i, j), c) in t.matrix() {
                    if c != 'G' {
                        v[i as usize - t.garbage_rows()] |= 1 << j;
                    }
                }
                while v.last() == Some(&0) {
                    v.pop();
                }
                out.entry((d == 1, v)).or_insert_with(|| format!("{path}!"));
            }
        }
        for k in "lr><2v".chars() {
            let mut t = s.clone();
            if step(&mut t, k) {
                q.push_back((t, format!("{path}{k}")));
            }
        }
    }
    out.into_iter().map(|((d, v), s)| (d, v, s)).collect()
}
fn main() {
    let r = Rc::new(Ruleset::jstris_180());
    for line in io::stdin().lock().lines() {
        let arg = serde_json::from_str(&line.unwrap()).unwrap();
        println!("{}", serde_json::to_string(&scan(&r, arg)).unwrap());
    }
}
